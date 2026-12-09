#!/usr/bin/env python3
"""
Load driver for the concierge WebSocket (the WebSocket counterpart of the JMeter plan concierge.jmx).

  python3 concierge_ws_load.py --connections 20 --inflight 2 --duration 60
  python3 concierge_ws_load.py --url ws://localhost:18080/ski-servlet/concierge-ws --connections 5 --duration 20 --out ws_run.csv

Each connection asks questions back to back, keeping up to --inflight open at a time (the server allows at most
CONCIERGE_WS_MAX_INFLIGHT per connection, 5 by default). The time of a question is from sending it to its answer.
Prints the answers, errors and timeouts, the share of degraded answers, throughput and p50/p95/p99. --out writes one CSV row
per question. The first --skip seconds (default: the ramp-up) are left out of the summary. pip install -r requirements.txt
"""
import argparse
import asyncio
import csv
import json
import os
import random
import time
from collections import Counter

import websockets

import _nodes

ap = argparse.ArgumentParser()
ap.add_argument("--url", default=_nodes.default_ws_url())
ap.add_argument("--connections", type=int, default=20)
ap.add_argument("--inflight", type=int, default=1, help="open questions per connection")
ap.add_argument("--duration", type=float, default=60)
ap.add_argument("--rampup", type=float, default=5, help="seconds over which the connections are opened")
ap.add_argument("--skip", type=float, help="leave the first N seconds out of the summary (default: the ramp-up)")
ap.add_argument("--recap-share", type=float, default=0.1, help="share of end-of-day recaps")
ap.add_argument("--skier-file", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "load-tests", "skier_ids.csv"))
ap.add_argument("--out")
a = ap.parse_args()
if not a.url:
    ap.error("no address: set ALB_DNS in load-tests/nodes.env, or pass --url ws://host/ski-servlet/concierge-ws")
skip = a.rampup if a.skip is None else a.skip

try:
    with open(a.skier_file) as f:
        SKIERS = [int(x) for x in f.read().split() if x.strip().isdigit()] or [7]
except OSError:
    SKIERS = [7]
FINAL = ("answer", "timeout", "error", "failed")
rows = []   # (start offset s, seconds, event, code, degraded)
START = time.monotonic()


async def connection(idx):
    await asyncio.sleep(a.rampup * idx / max(1, a.connections))
    stop_at = START + a.duration
    try:
        async with websockets.connect(a.url, ping_interval=None, max_size=1 << 20) as ws:
            pending = {}
            loop = asyncio.get_running_loop()

            async def reader():
                async for raw in ws:
                    m = json.loads(raw)
                    rid = m.get("requestId")
                    if m.get("event") in FINAL and rid in pending:
                        fut = pending.pop(rid)
                        if not fut.done():
                            fut.set_result(m)

            task = asyncio.create_task(reader())

            async def asker(k):
                n = 0
                while time.monotonic() < stop_at:
                    n += 1
                    rid = f"{idx}-{k}-{n}"
                    msg = {"requestId": rid, "skierID": random.choice(SKIERS)}
                    if random.random() < a.recap_share:
                        msg["kind"] = "recap"
                    else:
                        msg["friendID"] = random.choice(SKIERS)
                        msg["question"] = "How did I do today, and which lift should I hit next to beat my friend?"
                    fut = loop.create_future()
                    pending[rid] = fut
                    t0 = time.monotonic()
                    await ws.send(json.dumps(msg))
                    m = await fut
                    rows.append((t0 - START, time.monotonic() - t0, m.get("event"), m.get("code"), bool(m.get("degraded"))))
                    if m.get("event") == "error" and m.get("code") in (429, 503):
                        await asyncio.sleep(float(m.get("retryAfterSec", 1)))

            await asyncio.gather(*[asker(k) for k in range(a.inflight)])
            task.cancel()
    except Exception as e:
        rows.append((time.monotonic() - START, 0.0, "connection-error", str(e)[:60], False))


async def main():
    await asyncio.gather(*[connection(i) for i in range(a.connections)])


asyncio.run(main())
if a.out:
    with open(a.out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["start_s", "seconds", "event", "code", "degraded"])
        w.writerows(rows)

kept = [r for r in rows if r[0] >= skip]
if not kept:
    raise SystemExit("no questions finished after the first %.0f s" % skip)
answers = sorted(r[1] for r in kept if r[2] == "answer")
span = max(r[0] + r[1] for r in kept) - min(r[0] for r in kept)
q = lambda p: answers[min(len(answers) - 1, int(p * len(answers)))] if answers else float("nan")
print(f"steady state (first {skip:g} s left out): {len(kept)} questions, {len(kept) / span:.1f} per second")
print("events:", dict(Counter((r[2], r[3]) for r in kept)))
print(f"degraded answers: {sum(1 for r in kept if r[2] == 'answer' and r[4])} of {len(answers)}")
if answers:
    print(f"answer time: mean {sum(answers) / len(answers):.3f}s  p50 {q(.5):.3f}s  p95 {q(.95):.3f}s  p99 {q(.99):.3f}s  max {answers[-1]:.3f}s")
