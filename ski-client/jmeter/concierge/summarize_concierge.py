#!/usr/bin/env python3
"""
Summary and checks of one concierge run (a folder of run_concierge.sh):

  python3 summarize_concierge.py RUN_DIR

Reads results.jtl (one sample per question: its time from sending to the final reply, and the outcome recorded by
concierge_reply.groovy), params.json, jmeter_status.json, status.csv (queue depth over time) and jobs.csv (the job rows
from PostgreSQL), and writes summary.md/.json and checks.md/.json.

Measured: the questions SENT after the warm-up and before the end of the sending time; their replies may come later.
  outcomes      answer (degraded or not), timeout (504: no answer within the server's wait), failed (502), refused (an
                error reply: 400, 429, 503), no final reply (none within the read timeout, or the connection broke)
  time          from sending the question to its final reply, in ms: p50/p95/p99 (nearest rank), mean, max
  queue depth   messages waiting in concierge.jobs, sampled every second
  job rows      server-side times (queue wait = started - created, agent work = finished - started) and the cost
                (cost per 1,000 questions = the cost of the measured questions' jobs / their number x 1,000)
Checks (is the run valid?): JMeter finished; every question got its final reply; nothing refused by the server's own
limits (400, 429); the target rate was reached (warn); the queue was empty at the start (warn); job rows found (warn).
Exit status 0 if the checks pass, 1 if one fails, 3 if the run is incomplete.
"""
import csv
import json
import math
import os
import sys


def pct(v, p):
    return v[max(0, math.ceil(p / 100 * len(v)) - 1)] if v else None


def dist(values):
    v = sorted(values)
    return {"n": len(v), "mean": round(sum(v) / len(v), 1) if v else None, "p50": pct(v, 50), "p95": pct(v, 95),
            "p99": pct(v, 99), "max": v[-1] if v else None}


def num(x):
    try:
        v = float(x)
        return int(v) if v.is_integer() else v
    except (TypeError, ValueError):
        return None


def main():
    run = sys.argv[1]
    P = json.load(open(os.path.join(run, "params.json")))
    status = json.load(open(os.path.join(run, "jmeter_status.json"))) if os.path.exists(os.path.join(run, "jmeter_status.json")) else {}
    rows, bad = [], 0
    with open(os.path.join(run, "results.jtl"), newline="") as f:
        for r in csv.DictReader(f):
            if None in r or None in r.values() or r.get("success") not in ("true", "false"):
                bad += 1
                continue
            rows.append(r)
    start = P.get("jmeter_start_ms") or (min(int(r["timeStamp"]) for r in rows) if rows else 0)
    w0, w1 = start + P["warmup_s"] * 1000, start + P["send_s"] * 1000
    questions = [r for r in rows if r["label"] in ("ask", "recap")]
    measured = [r for r in questions if w0 <= int(r["timeStamp"]) < w1]

    def outcome(r):
        e = r.get("c_event") or "no-reply"
        if e == "answer":
            return "answer, degraded" if r.get("c_degraded") == "true" else "answer"
        if e == "error":
            return "refused %s" % (r.get("c_code") or "?")
        return {"no-reply": "no final reply", "wrong-reply": "wrong reply", "unexpected": "unexpected reply"}.get(e, e)

    counts = {}
    for r in measured:
        counts[outcome(r)] = counts.get(outcome(r), 0) + 1
    n = len(measured)
    el = lambda rs: [int(r["elapsed"]) for r in rs]
    replied = [r for r in measured if outcome(r) not in ("no final reply", "wrong reply", "unexpected reply")]
    times = {
        "all final replies": dist(el(replied)),
        "answers": dist(el([r for r in measured if outcome(r).startswith("answer")])),
        "answers, not degraded": dist(el([r for r in measured if outcome(r) == "answer"])),
        "answers, degraded": dist(el([r for r in measured if outcome(r) == "answer, degraded"])),
        "timeouts": dist(el([r for r in measured if outcome(r) == "timeout"])),
    }
    by_kind = {k: {"questions": len(rs), "answers": sum(1 for r in rs if outcome(r).startswith("answer")), "time_ms": dist(el(rs))}
               for k, rs in (("ask", [r for r in measured if r["label"] == "ask"]), ("recap", [r for r in measured if r["label"] == "recap"]))}
    window_s = (w1 - w0) / 1000
    rate = round(n / window_s, 2) if window_s > 0 else None

    # queue depth over time
    qd = {"samples": 0}
    sp = os.path.join(run, "status.csv")
    if os.path.exists(sp):
        st = list(csv.DictReader(open(sp)))
        depth = [(int(s["epoch_ms"]), num(s["queue_depth"])) for s in st if num(s["queue_depth"]) is not None]
        waiting = [num(s["waiting"]) for s in st if num(s["waiting"]) is not None and w0 <= int(s["epoch_ms"]) < w1]
        inwin = [d for t, d in depth if w0 <= t < w1]
        qd = {"samples": len(depth), "at_start": depth[0][1] if depth else None,
              "measured_max": max(inwin) if inwin else None, "measured_mean": round(sum(inwin) / len(inwin), 1) if inwin else None,
              "run_max": max(d for _, d in depth) if depth else None, "at_end": depth[-1][1] if depth else None,
              "server_waiting_max": max(waiting) if waiting else None}

    # job rows of the measured questions
    jobs = {"found": 0}
    jp = os.path.join(run, "jobs.csv")
    if os.path.exists(jp):
        by_id = {j["job_id"]: j for j in csv.DictReader(open(jp))}
        mine = [by_id[r["c_jobid"]] for r in measured if r.get("c_jobid") in by_id]
        stat = {}
        for j in mine:
            stat[j["status"]] = stat.get(j["status"], 0) + 1
        qwait = [num(j["started_ms"]) - num(j["created_ms"]) for j in mine if num(j["started_ms"]) and num(j["created_ms"])]
        work = [num(j["finished_ms"]) - num(j["started_ms"]) for j in mine if num(j["finished_ms"]) and num(j["started_ms"])]
        cost = sum(num(j["cost_usd"]) or 0 for j in mine)
        jobs = {"found": len(mine), "of_questions_with_job_id": sum(1 for r in measured if r.get("c_jobid")),
                "status": stat, "degraded": sum(1 for j in mine if j["degraded"] in ("t", "true")),
                "llm_calls": sum(int(num(j["llm_calls"]) or 0) for j in mine), "retries": sum(int(num(j["retries"]) or 0) for j in mine),
                "tokens_in": sum(int(num(j["tokens_in"]) or 0) for j in mine), "tokens_out": sum(int(num(j["tokens_out"]) or 0) for j in mine),
                "cost_usd": round(cost, 6), "cost_per_1000_questions_usd": round(cost / len(mine) * 1000, 4) if mine else None,
                "queue_wait_ms": dist([int(x) for x in qwait]), "agent_work_ms": dist([int(x) for x in work])}

    S = {"condition": P["condition"], "model_settings": P.get("model_settings"), "rate_target": P["rate"],
         "rate_sent": rate, "measured_s": window_s, "questions": n, "outcomes": counts, "time_to_final_reply_ms": times,
         "by_kind": by_kind, "queue_depth": qd, "jobs": jobs, "bad_rows": bad}

    # ---- checks
    incomplete = []
    if status.get("exit") != 0 or not status.get("end_of_run"):
        incomplete.append("JMeter exit %s, end of run: %s" % (status.get("exit"), status.get("end_of_run")))
    if bad:
        incomplete.append("%d damaged lines in results.jtl" % bad)
    checks = [("JMeter run complete", "FAIL" if incomplete else "PASS",
               "; ".join(incomplete) if incomplete else "exit 0, end of run, %d questions sent in all" % len(questions))]
    lost = sum(v for k, v in counts.items() if k in ("no final reply", "wrong reply", "unexpected reply"))
    checks.append(("every question got its final reply", "FAIL" if lost or n == 0 else "PASS",
                   "%d of %d measured questions without one (%s)" % (lost, n, ", ".join("%s %d" % (k, v) for k, v in counts.items()
                   if k in ("no final reply", "wrong reply", "unexpected reply")) or "none") if n else "no questions measured"))
    own = {k: v for k, v in counts.items() if k in ("refused 400", "refused 429")}
    checks.append(("nothing refused by the server's own limits", "FAIL" if own else "PASS",
                   "; ".join("%s: %d" % (k, v) for k, v in own.items()) + " (400: a bad question; 429: the server's per-client "
                   "limit CONCIERGE_RATE_PER_SEC or 5 open questions per connection)" if own else "no 400 or 429 replies"))
    if counts.get("refused 503"):
        checks.append(("load shed by the server (503)", "WARN", "%d questions refused with 503 (queue full, or the server's "
                       "waiting limit CONCIERGE_MAX_WAITING): part of the result, say so" % counts["refused 503"]))
    # the timer sends exactly rate x send_s questions, at random (Poisson) moments: a part of the run holds about
    # rate x its length, give or take a few standard deviations (sqrt of that), so compare the whole run with the plan
    planned = round(P["rate"] * P["send_s"])
    expected = P["rate"] * window_s
    low = expected - 3 * math.sqrt(expected)
    held = len(questions) >= 0.98 * planned and n >= low
    checks.append(("target rate reached", "PASS" if held else "WARN",
                   "%d of %d planned questions sent; %d in the measured %g s (expected about %.0f at %g/s, at least %.0f "
                   "with random arrival times)%s" % (len(questions), planned, n, window_s, expected, P["rate"], max(low, 0),
                   "" if held else ": too few connections for the reply times? raise CONCIERGE_CONNECTIONS")))
    checks.append(("queue empty at the start", "PASS" if qd.get("at_start") == 0 else "WARN",
                   "queue depth %s when the run started%s" % (qd.get("at_start"), "" if qd.get("at_start") == 0 else
                   ": older jobs were waiting and come before this run's")))
    checks.append(("job rows found", "PASS" if jobs.get("found") and jobs["found"] == jobs.get("of_questions_with_job_id") else "WARN",
                   "%s of %s questions with a job id" % (jobs.get("found"), jobs.get("of_questions_with_job_id", "?")) if "of_questions_with_job_id" in jobs
                   else "no jobs.csv (the database was not reachable): no server-side times or cost"))
    verdict = "FAIL" if any(c[1] == "FAIL" for c in checks) else "PASS"

    # ---- write
    f = lambda v: "-" if v is None else v
    md = ["# Concierge run: %s" % P["label"], "",
          "Model condition: **%s**%s. Questions: %d sent in the measured %g s (%s/s, target %g/s), %d users (WebSocket connections)." % (
              P["condition"], " (%s)" % P["model_settings"] if P.get("model_settings") else "", n, window_s, f(rate), P["rate"], P["connections"]),
          "", "## Outcomes", "", "| outcome | questions | share |", "|---|---|---|"]
    for k, v in sorted(counts.items(), key=lambda kv: -kv[1]):
        md.append("| %s | %d | %.1f%% |" % (k, v, 100 * v / n))
    md += ["", "## Time from sending a question to its final reply (ms)", "",
           "| questions | n | mean | p50 | p95 | p99 | max |", "|---|---|---|---|---|---|---|"]
    for k, d in times.items():
        md.append("| %s | %d | %s | %s | %s | %s | %s |" % (k, d["n"], f(d["mean"]), f(d["p50"]), f(d["p95"]), f(d["p99"]), f(d["max"])))
    for k, d in by_kind.items():
        t = d["time_ms"]
        md.append("| %s (%d answered) | %d | %s | %s | %s | %s | %s |" % (k, d["answers"], t["n"], f(t["mean"]), f(t["p50"]), f(t["p95"]), f(t["p99"]), f(t["max"])))
    md += ["", "## Queue depth (concierge.jobs, sampled every second)", "",
           "At the start %s; during the measured window max %s, mean %s; highest in the run %s; at the end %s. Questions the "
           "server held for an answer: at most %s." % (f(qd.get("at_start")), f(qd.get("measured_max")), f(qd.get("measured_mean")),
                                                      f(qd.get("run_max")), f(qd.get("at_end")), f(qd.get("server_waiting_max")))]
    md += ["", "## Job rows (PostgreSQL)", ""]
    if jobs.get("found"):
        qw, aw = jobs["queue_wait_ms"], jobs["agent_work_ms"]
        md += ["%d job rows: %s; %d degraded. Model calls %d (retries %d), tokens %d in / %d out, cost $%s: **$%s per 1,000 questions**." % (
                   jobs["found"], ", ".join("%s %d" % kv for kv in sorted(jobs["status"].items())), jobs["degraded"], jobs["llm_calls"],
                   jobs["retries"], jobs["tokens_in"], jobs["tokens_out"], jobs["cost_usd"], f(jobs["cost_per_1000_questions_usd"])), "",
               "| server side (ms) | n | mean | p50 | p95 | p99 | max |", "|---|---|---|---|---|---|---|",
               "| queue wait (picked up - created) | %d | %s | %s | %s | %s | %s |" % (qw["n"], f(qw["mean"]), f(qw["p50"]), f(qw["p95"]), f(qw["p99"]), f(qw["max"])),
               "| agent work (finished - picked up) | %d | %s | %s | %s | %s | %s |" % (aw["n"], f(aw["mean"]), f(aw["p50"]), f(aw["p95"]), f(aw["p99"]), f(aw["max"]))]
        if jobs["status"].get("queued") == jobs["found"]:
            md += ["", "No job was picked up (all still `queued`): no agent was taking jobs from concierge.jobs."]
    else:
        md.append("No job rows: %s." % ("the database was not reachable" if not os.path.exists(jp) else "none matched the questions' job ids"))
    open(os.path.join(run, "summary.md"), "w").write("\n".join(md) + "\n")
    json.dump(S, open(os.path.join(run, "summary.json"), "w"), indent=2)
    cm = ["# Checks: %s%s" % (verdict, " (INCOMPLETE)" if incomplete else ""), "", "| check | result | detail |", "|---|---|---|"]
    cm += ["| %s | %s | %s |" % c for c in checks]
    open(os.path.join(run, "checks.md"), "w").write("\n".join(cm) + "\n")
    json.dump({"verdict": verdict, "incomplete": bool(incomplete), "checks": [{"name": a, "result": b, "detail": c} for a, b, c in checks]},
              open(os.path.join(run, "checks.json"), "w"), indent=2)
    print("\n".join(md) + "\n\n" + "\n".join(cm))
    return 3 if incomplete else (1 if verdict == "FAIL" else 0)


if __name__ == "__main__":
    sys.exit(main())
