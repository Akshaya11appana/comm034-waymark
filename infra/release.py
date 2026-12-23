"""Reproducible file selection, identity-only host storage and live revision checks."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
from subprocess import run, check_output
from tempfile import TemporaryDirectory
from time import sleep
from urllib.request import urlopen
from zipfile import ZipFile, ZIP_DEFLATED

BASE = Path(__file__).resolve().parents[1]
RUNTIME = sorted(
    file.relative_to(BASE).as_posix()
    for pattern in ("*.py", "*.sql", "templates/*.html", "static/*", "examples/*.txt",
                    "host.json", "requirements.txt", "stopwords.txt")
    for file in BASE.glob(pattern) if file.is_file()
)


def archive(target):
    stamp = sha256()
    with ZipFile(target, "w", compression=ZIP_DEFLATED) as z, TemporaryDirectory() as tmp:
        for path in RUNTIME:
            source = BASE / path
            stamp.update(path.encode() + b"\x00" + sha256(source.read_bytes()).digest())
            z.write(source, path)
        rev = Path(tmp) / "revision.txt"
        rev.write_text(stamp.hexdigest(), encoding="ascii")
        z.write(rev, rev.name)
    return stamp.hexdigest()


def confirm(host, expected, attempts):
    for _ in range(attempts):
        try:
            with urlopen("https://" + host + "/health", timeout=8) as r:
                result = json.load(r)
            if result.get("mode") == "Azure" and result["revision"] == expected:
                print("Verified live revision", expected, flush=True)
                return True
        except (OSError, ValueError, KeyError):
            pass
        sleep(4)
    return False


def prepare(az, target, account):
    # Exact, empty provider settings can mask the identity-based setting group.
    cmd = [az, "functionapp", "config", "appsettings"]
    values = {s["name"]: s["value"] for s in json.loads(check_output(
        cmd + ["list", *target, "-o", "json"], text=True))}
    if any(values.get(name) != account for name in
           ("WAY_ACCOUNT", "AzureWebJobsStorage__accountName")):
        raise SystemExit("Account mismatch")
    bad = []
    for key in ("AzureWebJobsStorage", "DEPLOYMENT_STORAGE_CONNECTION_STRING"):
        if key in values:
            parsed = dict(x.split("=", 1) for x in values[key].split(";") if "=" in x)
            if parsed.get("AccountName") != account or parsed.get("AccountKey") != "":
                raise SystemExit("Unexpected connection. Review configuration.")
            bad.append(key)
    if bad:
        run(cmd + ["delete", *target, "--setting-names", *bad, "-o", "none",
                   "--only-show-errors"], check=True)
        print("Activated managed identity settings.", flush=True)
        sleep(18)


if __name__ == "__main__":
    az = shutil.which("az")
    sub, group, site, store, host = [os.environ["WAY_"+k]
                                    for k in ("SUB", "GROUP", "SITE", "ACCOUNT", "HOST")]
    selected = check_output([az, "account", "show", "--query", "id", "-o", "tsv"],
                            text=True).strip()
    if selected.lower() != sub.lower() or not site.startswith("waymark-"):
        raise SystemExit("Select the correct deployment profile")
    args = ["--subscription", sub, "--resource-group", group, "--name", site]
    prepare(az, args, store)
    with TemporaryDirectory() as tmp:
        package = str(Path(tmp)/"app.zip")
        revision = archive(package)
        if confirm(host, revision, 3):
            raise SystemExit(0)
        deploy = run([az, "functionapp", "deployment", "source", "config-zip",
                      *args, "--src", package, "--build-remote", "true",
                      "--timeout", "600", "--only-show-errors", "-o", "none"],
                     capture_output=True, text=True)
        if deploy.returncode:
            print("Azure CLI status", deploy.returncode, "checking the served revision")
        if not confirm(host, revision, 30):
            raise SystemExit("Deployment did not serve the expected revision.")
