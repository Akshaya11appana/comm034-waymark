"""Build an independent relational reporting file and atomically publish it."""
from contextlib import contextmanager
from hashlib import sha256
import hmac
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory
from time import monotonic
import zlib

from index_store import utc

ROOT = Path(__file__).parent
SCHEMA = (ROOT / "schema.sql").read_text()
SUMMARY = (ROOT / "summary.sql").read_text()
RANKED = """SELECT word, SUM(uses) AS uses, SUM(starts) AS starts,
            SUM(uses>0) AS coverage FROM term GROUP BY word HAVING SUM(uses)>0
            ORDER BY uses DESC, word LIMIT 12"""
OPENINGS = """SELECT word, SUM(starts) AS times FROM term GROUP BY word
              HAVING SUM(starts)>0 ORDER BY times DESC, word LIMIT 10"""
HISTORY = "SELECT * FROM refresh ORDER BY seq DESC LIMIT 10"


@contextmanager
def opened(data):
    with TemporaryDirectory() as tmp:
        file = Path(tmp) / "ledger.db"
        if data is not None:
            file.write_bytes(zlib.decompress(data))
        con = sqlite3.connect(file)
        con.row_factory = sqlite3.Row
        try:
            con.executescript(SCHEMA)
            yield con, file
        finally:
            con.close()


def insert(db, item):
    key = item["digest"]
    db.execute("INSERT INTO draft VALUES (?,?,?,?)",
               (key, item["name"], item["created"], item["size"]))
    uses, first = item["words"], item["starts"]
    db.executemany("INSERT INTO term VALUES (?,?,?,?)",
                   ((key, t, uses.get(t, 0), first.get(t, 0))
                    for t in uses.keys() | first.keys()))
    db.executemany("INSERT INTO length VALUES (?,?,?)",
                   ((key, k, v) for k, v in item["bins"].items()))


def allowed(store, ticket):
    if not re.fullmatch(r"[0-9a-f]{64}\.[0-9a-f]{48}", ticket):
        raise PermissionError
    key, nonce = ticket.split(".")
    record = store.get(key)
    if not record or not hmac.compare_digest(record["permit"], sha256(nonce.encode()).hexdigest()):
        raise PermissionError
    return key


def publish(store, trigger, ticket=""):
    target = allowed(store, ticket) if trigger == "Manual" else None
    start = monotonic()
    for attempt in range(4):
        data, version = store.load()
        with opened(data) as (db, file):
            known = {r[0] for r in db.execute("SELECT id FROM draft")}
            if target in known:
                return dict(added=0, total=len(known), current=True)
            added = scanned = 0
            for doc in store.records():
                scanned += 1
                if doc["digest"] not in known:
                    insert(db, doc)
                    added += 1
            total = len(known) + added
            elapsed = round(1000 * (monotonic() - start))
            db.execute("INSERT INTO refresh VALUES(NULL,?,?,?,?,?,?)",
                       (utc(), trigger, added, scanned, total, elapsed))
            db.commit()
            payload = zlib.compress(file.read_bytes())
            if store.swap(payload, version):
                return dict(added=added, total=total, current=False)
    raise RuntimeError("Warehouse write conflict")


def report(store):
    data, _ = store.load()
    with opened(data) as (db, _):
        return dict(summary=dict(db.execute(SUMMARY).fetchone()),
                    terms=[dict(row) for row in db.execute(RANKED)],
                    openings=[dict(row) for row in db.execute(OPENINGS)],
                    history=[dict(row) for row in db.execute(HISTORY)])
