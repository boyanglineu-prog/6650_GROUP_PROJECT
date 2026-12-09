#!/usr/bin/env python3
"""
Samples the concierge pipeline once per interval and writes one CSV row per sample (standard library only).

  python3 concierge_sampler.py --out run.csv --interval 1
  python3 concierge_sampler.py --agent http://<agent-ip>:8090 --server http://<alb-or-server>/ski-servlet --out run.csv

Without --agent and --server the addresses come from AGENT_IP and ALB_DNS (the environment, or load-tests/nodes.env).

Columns: the queue depth of concierge.jobs (from the servlet's GET /concierge/status), and the agent's own counters from
its GET /health: jobs in flight, jobs done / ok / degraded, model attempts, timeouts, 429s, the circuit breaker state,
and the cost so far. Run it on the laptop during a JMeter run; plot queue depth and the degraded share over time.
Counters are cumulative: reset them between runs with `curl -X POST <agent>/reset`.
"""
import argparse
import csv
import json
import os
import time
import urllib.request


def load_nodes_env():
    """KEY=VALUE lines of load-tests/nodes.env (next to this folder, or in the current folder); the environment wins."""
    values = {}
    for path in (os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "load-tests", "nodes.env"), "nodes.env"):
        if os.path.exists(path):
            with open(path) as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        values[k.strip()] = v.strip()
            break
    for k in ("ALB_DNS", "AGENT_IP"):
        if os.environ.get(k):
            values[k] = os.environ[k]
    return values


nodes = load_nodes_env()
ap = argparse.ArgumentParser()
ap.add_argument("--agent", default=("http://%s:8090" % nodes["AGENT_IP"]) if nodes.get("AGENT_IP") else None,
                help="the agent's health address; default: http://AGENT_IP:8090 from nodes.env")
ap.add_argument("--server", default=("http://%s/ski-servlet" % nodes["ALB_DNS"]) if nodes.get("ALB_DNS") else None,
                help="the servers' address; default: http://ALB_DNS/ski-servlet from nodes.env")
ap.add_argument("--out", required=True)
ap.add_argument("--interval", type=float, default=1.0)
ap.add_argument("--seconds", type=float, default=0, help="stop after this many seconds (0: until Ctrl+C)")
a = ap.parse_args()
if not a.agent or not a.server:
    ap.error("set AGENT_IP and ALB_DNS in load-tests/nodes.env, or pass --agent and --server")


def get(url):
    try:
        with urllib.request.urlopen(url, timeout=3) as r:
            return json.loads(r.read())
    except Exception:
        return {}


cols = ["elapsed_s", "queue_depth", "agent_in_flight", "jobs_done", "jobs_ok", "jobs_degraded", "llm_attempts",
        "llm_timeouts", "llm_429", "llm_5xx", "llm_breaker_rejected", "breaker_state", "breaker_opens", "cost_usd"]
start = time.time()
with open(a.out, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(cols)
    while True:
        t = time.time()
        h = get(a.agent.rstrip("/") + "/health")
        s = get(a.server.rstrip("/") + "/concierge/status")
        st, br = h.get("stats", {}), h.get("breaker", {})
        w.writerow([round(t - start, 1), s.get("queueDepth", ""), st.get("in_flight", ""), st.get("jobs_done", 0),
                    st.get("jobs_ok", 0), st.get("jobs_degraded", 0), st.get("llm_attempts", 0), st.get("llm_timeouts", 0),
                    st.get("llm_429", 0), st.get("llm_5xx", 0), st.get("llm_breaker_rejected", 0), br.get("state", ""),
                    br.get("opens", ""), st.get("cost_usd", "")])
        f.flush()
        if a.seconds and t - start >= a.seconds:
            break
        time.sleep(max(0.0, a.interval - (time.time() - t)))
