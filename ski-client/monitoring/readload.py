#!/usr/bin/env python3
"""Read load for the connection-pool experiment. Runs on a Tomcat node, against localhost.

usage: python3 readload.py <base-url> <threads> <seconds>
Each thread keeps one HTTP connection open and calls GET /skiers/<random id>/stats back to back.
Prints one JSON line: requests, requests/s, p50/p95/p99 latency in ms, and the number of non-2xx/404 answers.
(404 = the skier has no rides yet: the database was still queried, so it counts as a normal answer.)
"""
import http.client, json, random, sys, threading, time
from urllib.parse import urlparse

base, threads, seconds = sys.argv[1], int(sys.argv[2]), float(sys.argv[3])
u = urlparse(base)
deadline = time.time() + seconds
lat, errors = [], [0]
lock = threading.Lock()

def worker():
    conn = http.client.HTTPConnection(u.hostname, u.port, timeout=10)
    mine, bad = [], 0
    while time.time() < deadline:
        path = "/ski-servlet/skiers/%d/stats" % random.randint(1, 100000)
        t = time.perf_counter()
        try:
            conn.request("GET", path)
            r = conn.getresponse()
            r.read()
            if r.status not in (200, 404):
                bad += 1
        except Exception:
            bad += 1
            conn.close()
            conn = http.client.HTTPConnection(u.hostname, u.port, timeout=10)
        mine.append((time.perf_counter() - t) * 1000)
    with lock:
        lat.extend(mine)
        errors[0] += bad

ts = [threading.Thread(target=worker) for _ in range(threads)]
for t in ts: t.start()
for t in ts: t.join()
lat.sort()
def pct(p): return round(lat[min(len(lat) - 1, int(len(lat) * p))], 1) if lat else 0
print(json.dumps({"requests": len(lat), "perSec": round(len(lat) / seconds), "p50": pct(0.5), "p95": pct(0.95),
                  "p99": pct(0.99), "errors": errors[0]}))
