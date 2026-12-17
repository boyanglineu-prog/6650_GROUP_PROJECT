#!/usr/bin/env python3
"""
Summary and checks of one concierge run (a folder of run_concierge.sh):

  python3 summarize_concierge.py RUN_DIR

Reads results.jtl (one sample per question: its time from sending to the final reply, and the outcome recorded by
concierge_reply.groovy), params.json, jmeter_status.json, status.csv (queue depth over time) and jobs.csv (the job rows
from PostgreSQL), and writes summary.md/.json and checks.md/.json.

Measured: the ask questions SENT after the warm-up and before the end of the sending time; their replies may come later.
Rows labelled post_* (the two-turn check and the sample recap after the load, check_post_run.py) are never counted.
  outcomes      answer (degraded or not), timeout (504: no answer within the server's wait), failed (502), refused (an
                error reply: 400, 429, 503), no final reply (none within the read timeout, or the connection broke)
  time          from sending the question to its final reply, in ms: p50/p95/p99 (nearest rank), mean, max
  queue depth   messages waiting in concierge.jobs, sampled every second
  job rows      server-side times (queue wait = started - created, agent work = finished - started) and the cost
                (cost per 1,000 questions = the cost of the measured questions' jobs / their number x 1,000), and why
                answers were degraded and jobs failed
Checks (is the run valid?): JMeter finished; every question got its final reply; nothing refused by the server's own
limits (400, 429); the target rate was reached (warn); the queue was empty at the start (warn); every expected job row
was found (warn) and finished (warn): otherwise the cost is PROVISIONAL (a lower bound), or unknown with no rows at all.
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


def missing_text(jobs):
    m = jobs["missing"]
    how = []
    if m["no_job_id"]:
        how.append("%d questions without a job id in their reply" % m["no_job_id"])
    if m["not_in_job_rows"]:
        how.append(("%d job ids not among the rows read" if jobs["rows_read"] else "%d job ids, but no job rows were read") % m["not_in_job_rows"])
    return "%d of %d expected job rows missing (%s)" % (m["total"], jobs["expected"], ", ".join(how))


def unfinished_text(jobs):
    u = jobs["unfinished"]
    after = jobs.get("rows_read_after_last_reply_s")
    return "%d of %d found jobs not finished when the rows were read%s (queued %d, running %d)" % (
        u["total"], jobs["found"], ", %g s after the last reply" % after if after is not None else "", u["queued"], u["running"])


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
    questions = [r for r in rows if r["label"] == "ask"]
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

    # job rows of the measured questions. EXPECTED: one per measured question the server accepted (a refused question
    # has no job). MISSING: an expected row that is not among the rows read, because the reply carried no job id (no
    # final reply) or the id is not in jobs.csv (or no rows were read at all). UNFINISHED: a row still queued or running.
    # Missing or unfinished rows make the cost PROVISIONAL: their cost is not in the sum yet, so it is a lower bound,
    # and the cost per 1,000 is that sum over all EXPECTED jobs (also a lower bound). No row at all: the cost is unknown.
    jp = os.path.join(run, "jobs.csv")
    rows_read = os.path.exists(jp)
    by_id = {j["job_id"]: j for j in csv.DictReader(open(jp))} if rows_read else {}
    expected = [r for r in measured if not outcome(r).startswith("refused")]
    with_id = [r for r in expected if r.get("c_jobid")]
    mine = [by_id[r["c_jobid"]] for r in with_id if r["c_jobid"] in by_id]
    missing = {"no_job_id": len(expected) - len(with_id), "not_in_job_rows": len(with_id) - len(mine)}
    missing["total"] = missing["no_job_id"] + missing["not_in_job_rows"]
    stat = {}
    for j in mine:
        stat[j["status"]] = stat.get(j["status"], 0) + 1
    reasons = {}
    for j in mine:
        why = "failed: " + (j["error"] or "no reason given") if j["status"] == "failed" else (
            "degraded: " + (j["fallback_reason"] or "no reason given") if j["degraded"] in ("t", "true") else None)
        if why:
            reasons[why] = reasons.get(why, 0) + 1
    unfinished = {s: stat.get(s, 0) for s in ("queued", "running")}
    unfinished["total"] = unfinished["queued"] + unfinished["running"]
    qwait = [num(j["started_ms"]) - num(j["created_ms"]) for j in mine if num(j["started_ms"]) and num(j["created_ms"])]
    work = [num(j["finished_ms"]) - num(j["started_ms"]) for j in mine if num(j["finished_ms"]) and num(j["started_ms"])]
    cost = sum(num(j["cost_usd"]) or 0 for j in mine)
    last_reply = max((int(r["timeStamp"]) + int(r["elapsed"]) for r in questions), default=None)
    read_ms = P.get("jobs_read_ms")
    jobs = {"rows_read": rows_read, "expected": len(expected), "found": len(mine), "missing": missing, "unfinished": unfinished,
            "cost_provisional": bool(missing["total"] or unfinished["total"]),
            "rows_read_after_last_reply_s": round((read_ms - last_reply) / 1000, 1) if rows_read and read_ms and last_reply else None,
            "status": stat, "reasons": reasons, "degraded": sum(1 for j in mine if j["degraded"] in ("t", "true")),
            "llm_calls": sum(int(num(j["llm_calls"]) or 0) for j in mine), "retries": sum(int(num(j["retries"]) or 0) for j in mine),
            "tokens_in": sum(int(num(j["tokens_in"]) or 0) for j in mine), "tokens_out": sum(int(num(j["tokens_out"]) or 0) for j in mine),
            "cost_usd": round(cost, 6) if mine else None,
            "cost_per_1000_questions_usd": round(cost / len(expected) * 1000, 4) if mine and expected else None,
            "queue_wait_ms": dist([int(x) for x in qwait]), "agent_work_ms": dist([int(x) for x in work])}

    S = {"condition": P["condition"], "model_settings": P.get("model_settings"), "rate_target": P["rate"],
         "rate_sent": rate, "measured_s": window_s, "questions": n, "outcomes": counts, "time_to_final_reply_ms": times,
         "queue_depth": qd, "jobs": jobs, "bad_rows": bad}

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
    m, u = jobs["missing"], jobs["unfinished"]
    checks.append(("every expected job row found", "WARN" if m["total"] else "PASS",
                   missing_text(jobs) + (": the cost is provisional" if jobs["found"] else ": the cost is unknown (provisional)")
                   if m["total"] else "%d of %d (one per measured question the server accepted)" % (jobs["found"], jobs["expected"])))
    if jobs["found"]:
        checks.append(("jobs finished when their rows were read", "WARN" if u["total"] else "PASS",
                       unfinished_text(jobs) + ": the cost is provisional" if u["total"] else "all %d found jobs done or failed" % jobs["found"]))
    verdict ="FAIL" if any(c[1] == "FAIL" for c in checks) else "PASS"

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
    md += ["", "## Queue depth (concierge.jobs, sampled every second)", "",
           "At the start %s; during the measured window max %s, mean %s; highest in the run %s; at the end %s. Questions the "
           "server held for an answer: at most %s." % (f(qd.get("at_start")), f(qd.get("measured_max")), f(qd.get("measured_mean")),
                                                      f(qd.get("run_max")), f(qd.get("at_end")), f(qd.get("server_waiting_max")))]
    md += ["", "## Job rows (PostgreSQL)", ""]
    if jobs["found"]:
        qw, aw = jobs["queue_wait_ms"], jobs["agent_work_ms"]
        if jobs["cost_provisional"]:
            cost_text = ("cost so far $%s: **$%s per 1,000 questions, PROVISIONAL**: %s. Their cost is not in it yet, so the "
                         "final cost is at least this (the cost per 1,000 is over all %d expected jobs)" % (
                             jobs["cost_usd"], f(jobs["cost_per_1000_questions_usd"]),
                             "; ".join(t for t in (missing_text(jobs) if m["total"] else "", unfinished_text(jobs) if u["total"] else "") if t),
                             jobs["expected"]))
        else:
            cost_text = "cost $%s: **$%s per 1,000 questions** (all %d expected jobs found and finished)" % (
                jobs["cost_usd"], f(jobs["cost_per_1000_questions_usd"]), jobs["expected"])
        md += ["%d of %d expected job rows found: %s; %d degraded. Model calls %d (retries %d), tokens %d in / %d out, %s." % (
                   jobs["found"], jobs["expected"], ", ".join("%s %d" % kv for kv in sorted(jobs["status"].items())), jobs["degraded"],
                   jobs["llm_calls"], jobs["retries"], jobs["tokens_in"], jobs["tokens_out"], cost_text), ""]
        if reasons:
            md += ["Why: %s." % ", ".join("%s %d" % kv for kv in sorted(reasons.items(), key=lambda kv: -kv[1])), ""]
        md += [
               "| server side (ms) | n | mean | p50 | p95 | p99 | max |", "|---|---|---|---|---|---|---|",
               "| queue wait (picked up - created) | %d | %s | %s | %s | %s | %s |" % (qw["n"], f(qw["mean"]), f(qw["p50"]), f(qw["p95"]), f(qw["p99"]), f(qw["max"])),
               "| agent work (finished - picked up) | %d | %s | %s | %s | %s | %s |" % (aw["n"], f(aw["mean"]), f(aw["p50"]), f(aw["p95"]), f(aw["p99"]), f(aw["max"]))]
        if jobs["status"].get("queued") == jobs["found"]:
            md += ["", "No job was picked up (all still `queued`): no agent was taking jobs from concierge.jobs."]
    elif jobs["expected"]:
        md.append("No job rows: %s. **Cost unknown, PROVISIONAL**: %s." % (
            "they could not be read (the database was not reachable)" if not jobs["rows_read"] else "none matched the questions' job ids",
            missing_text(jobs)))
    else:
        md.append("No job rows expected (no measured question was accepted).")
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
