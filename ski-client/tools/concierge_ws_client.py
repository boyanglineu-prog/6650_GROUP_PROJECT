#!/usr/bin/env python3
"""
Chat with the SkiTrak Concierge over the WebSocket (ws://<ALB>/ski-servlet/concierge-ws).

  python3 concierge_ws_client.py --skier 7 --friend 8 "How did I do today, and which lift should I hit next?"
  python3 concierge_ws_client.py --skier 7 --recap
  python3 concierge_ws_client.py --skier 7 "first question" "second question"     # asked at once, answered as they finish
  python3 concierge_ws_client.py --skier 7 --interactive                           # one question per line, Ctrl+D to stop

The address is ws://ALB_DNS/ski-servlet/concierge-ws, with ALB_DNS from the environment or load-tests/nodes.env;
--url overrides it (for example ws://localhost:8080/ski-servlet/concierge-ws for one node). pip install -r requirements.txt
"""
import argparse
import asyncio
import json
import sys
import time

import websockets

import _nodes

ap = argparse.ArgumentParser()
ap.add_argument("questions", nargs="*", help="the questions (all sent at once)")
ap.add_argument("--url", default=_nodes.default_ws_url())
ap.add_argument("--skier", type=int, required=True)
ap.add_argument("--friend", type=int)
ap.add_argument("--resort", type=int)
ap.add_argument("--day", type=int)
ap.add_argument("--recap", action="store_true", help="the end-of-day recap instead of a question")
ap.add_argument("--interactive", action="store_true")
ap.add_argument("--raw", action="store_true", help="print the JSON messages as they arrive")
a = ap.parse_args()
if not a.url:
    ap.error("no address: set ALB_DNS in load-tests/nodes.env, or pass --url ws://host/ski-servlet/concierge-ws")
if not (a.questions or a.recap or a.interactive):
    ap.error("give a question, or --recap, or --interactive")

FINAL = ("answer", "timeout", "error", "failed")


def message(rid, text):
    m = {"requestId": rid, "skierID": a.skier}
    if a.recap:
        m["kind"] = "recap"
    else:
        m["question"] = text
    for key, val in (("friendID", a.friend), ("resortID", a.resort), ("dayID", a.day)):
        if val:
            m[key] = val
    return m


def show(m, t0):
    if a.raw:
        print(json.dumps(m))
        return
    ev, rid = m.get("event"), m.get("requestId", "")
    dt = time.monotonic() - t0
    if ev == "connected":
        print(f"connected (up to {m.get('maxInFlight')} questions at once)")
    elif ev == "queued":
        print(f"[{dt:5.1f}s] {rid}: queued (job {m.get('jobId')})")
    elif ev == "answer":
        tag = " [degraded: %s]" % m.get("fallbackReason") if m.get("degraded") else ""
        print(f"[{dt:5.1f}s] {rid}: {m.get('answer')}{tag}")
    elif ev == "timeout":
        print(f"[{dt:5.1f}s] {rid}: not finished in time; {m.get('error')}")
    else:
        print(f"[{dt:5.1f}s] {rid}: {ev} {m.get('code', '')} {m.get('message', '')}")


async def main():
    t0 = time.monotonic()
    async with websockets.connect(a.url, ping_interval=None, max_size=1 << 20) as ws:
        pending = set()

        async def reader():
            async for raw in ws:
                m = json.loads(raw)
                show(m, t0)
                if m.get("event") in FINAL:
                    pending.discard(m.get("requestId"))

        task = asyncio.create_task(reader())
        if a.interactive:
            loop = asyncio.get_running_loop()
            n = 0
            while True:
                line = await loop.run_in_executor(None, sys.stdin.readline)
                if not line:
                    break
                if line.strip():
                    n += 1
                    pending.add(f"q{n}")
                    await ws.send(json.dumps(message(f"q{n}", line.strip())))
        else:
            texts = a.questions or [""]
            for n, text in enumerate(texts, start=1):
                pending.add(f"q{n}")
                await ws.send(json.dumps(message(f"q{n}", text)))
        while pending:
            await asyncio.sleep(0.05)
        task.cancel()


asyncio.run(main())
