#!/usr/bin/env python3
"""
Samples the concierge once per interval during a run (standard library only); run_concierge.sh starts and stops it.

  python3 sample_status.py --server http://localhost:8080/ski-servlet --out status.csv

Columns: epoch_ms; queue_depth (messages in concierge.jobs, from the server's GET /concierge/status); waiting,
completed, timed_out, poll_errors (that server's waiter: questions it holds for an answer, and its counters).
Behind the load balancer each sample comes from one of the servers: the queue depth is the shared queue's, the waiter
columns are that one server's. An unanswered poll leaves the row's values empty. Stops on SIGTERM or Ctrl-C.
"""
import argparse
import csv
import json
import signal
import sys
import time
import urllib.request

stop = False


def on_signal(*_):
    global stop
    stop = True


def get(url):
    try:
        with urllib.request.urlopen(url, timeout=2) as r:
            return json.loads(r.read())
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--server", required=True, help="base address, e.g. http://localhost:8080/ski-servlet")
    ap.add_argument("--out", required=True)
    ap.add_argument("--interval", type=float, default=1.0)
    a = ap.parse_args()
    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)
    with open(a.out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["epoch_ms", "queue_depth", "waiting", "completed", "timed_out", "poll_errors"])
        while not stop:
            t = time.time()
            s = get(a.server.rstrip("/") + "/concierge/status") or {}
            waiter = s.get("waiter") or {}
            w.writerow([int(t * 1000), s.get("queueDepth", ""), waiter.get("waiting", ""), waiter.get("completed", ""),
                        waiter.get("timedOut", ""), waiter.get("pollErrors", "")])
            f.flush()
            while not stop and time.time() - t < a.interval:
                time.sleep(0.05)
    return 0


if __name__ == "__main__":
    sys.exit(main())
