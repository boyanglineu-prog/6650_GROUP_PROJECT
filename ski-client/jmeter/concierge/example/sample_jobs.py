#!/usr/bin/env python3
"""
SAMPLE DATA for the example comparison. NOT the agent: it calls no model and no tools, and its answers are placeholders.

  python3 sample_jobs.py --condition healthy --seconds 140 \
      --psql "psql -h localhost -p 55434 -U ski -d ski" --rabbit-env ~/skitrak-local/local.env

For the local stack only. Like an agent it takes job messages off concierge.jobs (WORKERS at a time, through RabbitMQ's
management API) and writes the job rows the way HANDSHAKE_AGENT.md says (running, then done or failed; a job older than
12 s when picked up is closed as failed with sla_expired_in_queue). The time it "spends" on a job and the outcome are
MADE UP, to imitate the three conditions of the assignment's mock model:
  healthy       one model call of about 1.2 s (log-normal, 0.4-4 s)
  slow          as healthy, but 40% of the calls stall (MOCK_LLM_TAIL_RATE=0.4, 15 s): the call is given up after 10 s,
                and the answer is the degraded "facts only" fallback (llm_timeout)
  rate-limited  30% of the call attempts get 429 (MOCK_LLM_RATE_LIMIT_RATE=0.3): retry after 0.5-1 s, at most 3
                attempts; after 3 refusals the degraded fallback (llm_rate_limited)
Tokens: ask 380-520 in / 60-140 out, recap 220-320 in / 80-160 out, only for calls that returned. Price (made up):
$0.50 per million tokens in, $1.50 per million out. No answer message is published (the local server reads the row).
On SIGTERM, or after --seconds, it stops taking jobs; jobs it was working on stay `running`.
"""
import argparse
import base64
import json
import math
import random
import re
import shlex
import signal
import subprocess
import threading
import time
import urllib.request

AGENT_LIMIT_MS = 12_000      # HANDSHAKE_AGENT.md: answer within 12 s; older than that when picked up -> failed
CALL_TIMEOUT_S = 10.0
PRICE_IN, PRICE_OUT = 0.50e-6, 1.50e-6
stop = threading.Event()


def now_ms():
    return int(time.time() * 1000)


class Db:
    def __init__(self, psql):
        self.cmd = shlex.split(psql) + ["-X", "-q", "-At", "-v", "ON_ERROR_STOP=1", "-c"]

    def run(self, sql):
        p = subprocess.run(self.cmd + [sql], capture_output=True, text=True)
        if p.returncode != 0:
            print("psql failed: %s" % p.stderr.strip()[:200])
            return None
        return p.stdout.strip()


class Queue:
    def __init__(self, url, user, password):
        self.url = url.rstrip("/") + "/api/queues/%2F/concierge.jobs/get"
        self.auth = "Basic " + base64.b64encode(("%s:%s" % (user, password)).encode()).decode()

    def take_one(self):
        body = json.dumps({"count": 1, "ackmode": "ack_requeue_false", "encoding": "auto"}).encode()
        req = urllib.request.Request(self.url, data=body, headers={"Authorization": self.auth, "content-type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                msgs = json.loads(r.read())
        except Exception as e:
            print("queue: %s" % e)
            return None
        return json.loads(msgs[0]["payload"]) if msgs else None


def model_call(rnd, condition):
    """One made-up model call: (seconds it takes, 'ok' | 'timeout' | '429')."""
    if condition == "rate-limited" and rnd.random() < 0.3:
        return 0.05, "429"
    if condition == "slow" and rnd.random() < 0.4:
        return CALL_TIMEOUT_S, "timeout"        # the 15 s tail, given up at the call timeout
    return min(4.0, max(0.4, rnd.lognormvariate(math.log(1.2), 0.35))), "ok"


def work(job, db, condition, seed):
    jid = str(job.get("jobId", ""))
    if not re.fullmatch(r"[0-9a-f-]{36}", jid):
        print("skipping a message without a job id")
        return
    rnd = random.Random("%s:%s:%s" % (seed, condition, jid))
    created = db.run("UPDATE concierge_job SET status='running', started_ms=%d WHERE job_id='%s' AND status='queued' "
                     "RETURNING created_ms" % (now_ms(), jid))
    if not created:
        return                                   # already finished (a second delivery) or not found
    if now_ms() - int(created) > AGENT_LIMIT_MS:
        db.run("UPDATE concierge_job SET status='failed', error='sla_expired_in_queue', llm_calls=0, retries=0, tokens_in=0, "
               "tokens_out=0, cost_usd=0, finished_ms=%d WHERE job_id='%s' AND status IN ('queued','running')" % (now_ms(), jid))
        return
    recap = job.get("kind") == "recap"
    time.sleep(rnd.uniform(0.06, 0.12))          # the two tool calls (stats, leaderboard)
    calls = retries = tin = tout = 0
    reason = None
    while True:
        calls += 1
        secs, result = model_call(rnd, condition)
        if stop.wait(secs):
            return                               # stopped while working: the row stays running
        if result == "ok":
            tin += rnd.randint(220, 320) if recap else rnd.randint(380, 520)
            tout += rnd.randint(80, 160) if recap else rnd.randint(60, 140)
            break
        if result == "timeout":
            reason = "llm_timeout"
            break
        if calls == 3:                           # 429 three times
            reason = "llm_rate_limited"
            break
        retries += 1
        if stop.wait(rnd.uniform(0.5, 1.0)):     # back off, then retry
            return
    cost = tin * PRICE_IN + tout * PRICE_OUT
    answer = "SAMPLE ANSWER (facts only, no model text)" if reason else "SAMPLE ANSWER (model text)"
    db.run("UPDATE concierge_job SET status='done', answer='%s', degraded=%s, fallback_reason=%s, error=NULL, llm_calls=%d, "
           "retries=%d, tokens_in=%d, tokens_out=%d, cost_usd=%.8f, finished_ms=%d WHERE job_id='%s' AND status IN "
           "('queued','running')" % (answer, "true" if reason else "false", "'%s'" % reason if reason else "NULL", calls,
                                     retries, tin, tout, cost, now_ms(), jid))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--condition", choices=["healthy", "slow", "rate-limited"], required=True)
    ap.add_argument("--psql", required=True, help='e.g. "psql -h localhost -p 55434 -U ski -d ski"')
    ap.add_argument("--rabbit-url", default="http://localhost:15672")
    ap.add_argument("--rabbit-user", default="ski")
    ap.add_argument("--rabbit-env", required=True, help="the file with RABBIT_PASSWORD= (local_stack.sh's local.env)")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--seconds", type=float, default=600)
    ap.add_argument("--seed", type=int, default=6650)
    a = ap.parse_args()
    password = None
    with open(a.rabbit_env) as f:
        for line in f:
            if line.startswith("RABBIT_PASSWORD="):
                password = line.strip().split("=", 1)[1]
    if not password:
        raise SystemExit("no RABBIT_PASSWORD in %s" % a.rabbit_env)
    db, queue = Db(a.psql), Queue(a.rabbit_url, a.rabbit_user, password)
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    free = threading.Semaphore(a.workers)
    end = time.time() + a.seconds
    taken = 0
    print("sample jobs (%s): %d workers, for %g s" % (a.condition, a.workers, a.seconds))
    while not stop.is_set() and time.time() < end:
        if not free.acquire(timeout=0.2):
            continue
        job = queue.take_one()
        if job is None:
            free.release()
            stop.wait(0.1)
            continue
        taken += 1

        def run(job=job):
            try:
                work(job, db, a.condition, a.seed)
            finally:
                free.release()
        threading.Thread(target=run, daemon=True).start()
    stop.set()
    print("sample jobs (%s): took %d jobs; stopped" % (a.condition, taken))


if __name__ == "__main__":
    main()
