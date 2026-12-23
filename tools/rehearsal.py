"""Run a local, volatile test with a real repeating interval, independent of Azure."""
import argparse
from threading import Thread, Event

from ledger import publish
from portal import store, web
from index_store import Memory


def repeat(stop, interval):
    if not isinstance(store, Memory):
        raise RuntimeError("Use a clean terminal without WAY_ACCOUNT to run locally.")
    while not stop.wait(interval):
        print("Local Timer", publish(store, "Local Timer"), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=int, default=28800)
    args = parser.parse_args()
    if args.seconds < 10 or not isinstance(store, Memory):
        parser.error("Use ten seconds or longer and an in-memory store.")
    event = Event()
    Thread(target=repeat, args=(event, args.seconds), daemon=True).start()
    try:
        web.run(host="127.0.0.1", port=5067, threaded=True)
    finally:
        event.set()
