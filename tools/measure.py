"""Measure a single cold key, renamed hits, duplicate coalescing and batch concurrency."""
import argparse
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
from statistics import median
from time import perf_counter
import requests

TEXT = ("Follow the river along the towpath. Turn left at the bridge. "
        "Pass through the orchard and keep the mill to your right. ")
ROOT = Path(__file__).resolve().parents[1]


def benchmark(url, dest, seed):
    conn = requests.Session()
    dest.mkdir(exist_ok=True, parents=True)
    rows = []
    def run(label, pairs):
        start = perf_counter()
        reply = conn.post(url + "/compare",
                          files=[("drafts", (name, data, "text/plain")) for name, data in pairs],
                          data={"metric": ["words", "starts", "lengths"]}, timeout=150)
        dt = 1000 * (perf_counter() - start)
        if reply.status_code != 200:
            raise RuntimeError(label, reply.status_code)
        data = reply.json()
        for r, (name, b) in zip(data["rows"], pairs, strict=True):
            assert r["digest"] == sha256(b).hexdigest()
            rows.append(dict(trial=label, name=name, bytes=len(b), state=r["state"],
                             digest=r["digest"], work_ms=r["ms"], server_ms=data["elapsed"],
                             roundtrip_ms=round(dt, 2)))
        print(label, [r["state"] for r in data["rows"]], round(dt), flush=True)
        with (dest/"timings.csv").open("w", newline="") as f:
            export = csv.DictWriter(f, list(rows[0]))
            export.writeheader()
            export.writerows(rows)
        return data, dt

    def document(label, n=850):
        return (f"Walk {seed} {label}. " + TEXT * n).encode()

    def save(name, data):
        (dest/(name+".json")).write_text(json.dumps(data, indent=2), encoding="utf-8")

    def refresh(ticket):
        r = conn.post(url+"/publish", data={"ticket": ticket}, timeout=120)
        r.raise_for_status()
        print("Manual", r.json(), flush=True)
        save("manual", r.json())
        save("after-manual", conn.get(url+"/report.json", timeout=60).json())

    save("runtime", conn.get(url+"/health", timeout=120).json())
    large = document("single", 7300)
    cold, t0 = run("first", [("long.txt", large)])
    assert cold["ticket"], "Use an unused run identifier."
    refresh(cold["ticket"])
    samples = []
    for i in range(5):
        hit, t = run("rename"+str(i), [(f"copy{i}.txt", large)])
        for metric in ["words", "starts", "lengths", "bins"]:
            assert hit["rows"][0][metric] == cold["rows"][0][metric]
        samples.append(t)
    mix = document("pair")
    run("mixed", [("other.txt", large), ("fresh.txt", mix), ("twin.txt", mix)])
    seq, par, hits = [], [], []
    for trial in range(3):
        orders = ["s", "p"] if trial % 2 == 0 else ["p", "s"]
        for mode in orders:
            group = [(f"walk{i}.txt", document(f"{mode}{trial}{i}")) for i in range(4)]
            if mode == "s":
                seq.append(sum(run(f"s{trial}-{i}", [x])[1] for i, x in enumerate(group)))
            else:
                par.append(run("p"+str(trial), group)[1])
                hits.append(run("warm"+str(trial), group)[1])
    stats = dict(cold=t0, warm=median(samples), singles=seq, parallel=par,
                 cached=hits, speedup=median(seq)/median(par), cache_gain=t0/median(samples))
    save("benchmark",stats)
    print(stats)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("site")
    cli.add_argument("output", type=Path)
    cli.add_argument("seed", help="New short alphanumeric trial label")
    args = cli.parse_args()
    benchmark(args.site.rstrip("/"), args.output, args.seed)
