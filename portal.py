from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import os
from pathlib import Path
from time import monotonic
import logging

from flask import Flask, request, render_template
from werkzeug.exceptions import HTTPException
from werkzeug.utils import secure_filename

from index_store import Azure, Memory, resolve, project
from ledger import publish, report
from reader import PLACES

ROOT = Path(__file__).parent
store = Azure(os.environ["WAY_ACCOUNT"], os.environ["WAY_CLIENT"]) if os.getenv(
    "WAY_ACCOUNT") else Memory()
rev = ROOT / "revision.txt"
revision = rev.read_text().strip() if rev.exists() else "local"
pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="draft")
web = Flask(__name__)
web.config.update(MAX_CONTENT_LENGTH=11*1024*1024, MAX_FORM_PARTS=20)


@web.after_request
def headers(response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'")
    return response


@web.errorhandler(Exception)
def failed(exc):
    if isinstance(exc, HTTPException):
        return {"error": exc.description}, exc.code
    if isinstance(exc, ValueError):
        return {"error": str(exc)[:135]}, 400
    if isinstance(exc, PermissionError):
        return {"error": "Compare a new draft first."}, 403
    logging.error("Service error of type %s", type(exc).__name__)
    return {"error": "Please retry shortly. The service could not finish."}, 503


@web.get("/")
def home():
    return render_template("compare.html", places=PLACES)


@web.get("/health")
def health():
    return dict(ok=True, revision=revision, mode=type(store).__name__)


@web.get("/examples")
def examples():
    return {"samples": [dict(name=p.name, text=p.read_text(encoding="utf-8"))
                        for p in sorted((ROOT / "examples").glob("*.txt"))]}


@web.post("/compare")
def compare():
    start = monotonic()
    files = request.files.getlist("drafts")
    choices = set(request.form.getlist("metric"))
    if not choices or choices - {"words", "starts", "lengths"}:
        raise ValueError("Choose word use, sentence starts or length.")
    if not 1 <= len(files) <= 10:
        raise ValueError("Choose between one and ten text files.")
    inputs, jobs = [], {}
    for upload in files:
        name = secure_filename(upload.filename or "")[:140]
        if not (upload.filename or "").lower().endswith(".txt"):
            raise ValueError("Use plain .txt files.")
        data = upload.read(1048577)
        if not 0 < len(data) <= 1048576:
            raise ValueError("Each draft must contain 1 byte to 1 MiB.")
        key = sha256(data).hexdigest()
        inputs.append((name, key, key in jobs))
        jobs.setdefault(key, (name, data))
    futures = {k: pool.submit(resolve, store, k, *info) for k, info in jobs.items()}
    rows, ticket = [], None
    for name, key, duplicate in inputs:
        doc, state, ms, receipt = futures[key].result()
        ticket = ticket or receipt
        rows.append(dict(name=name, digest=key, state="Shared" if duplicate else state,
                         ms=None if duplicate else ms, size=doc["size"],
                         **project(doc, choices)))
    return dict(rows=rows, ticket=ticket, workers=min(4, len(jobs)),
                elapsed=round((monotonic() - start) * 1000, 2))


@web.post("/publish")
def refresh():
    return publish(store, "Manual", request.form.get("ticket", ""))


@web.get("/record")
def ledger():
    return render_template("record.html", **report(store))


@web.get("/report.json")
def summary():
    return report(store)


if __name__ == "__main__":
    web.run(host="127.0.0.1", port=5067, threaded=True)
