#!/usr/bin/env python3
"""
Regression test of the job-row accounting in summarize_concierge.py and compare_concierge.py (a few seconds; no JMeter,
server or database needed):

  python3 test_summarize_concierge.py

Builds small run folders by hand (results.jtl, job rows, settings) and checks the summary: the cost is final only when
every expected job row (one per measured question the server accepted) was found and finished. Missing rows (no job id
in the reply, a job id not among the rows read, or no rows read at all) and unfinished jobs make it PROVISIONAL, with
the counts; with no rows at all the cost is unknown. Exit status 0 if every case passes.
"""
import csv
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
START = 1_800_000_000_000          # the run's JMeter start (ms); warm-up 10 s, sending 40 s
COST = 0.0004                      # each finished job's cost


def make_run(root, name, questions, jobs, more_rows=(), reasons=None):
    """questions: (event, code, jobid) per measured question; jobs: (jobid, status) per row, or None for no jobs.csv;
    more_rows: (label, start in s, elapsed) of results that are not load questions; reasons: {jobid: (fallback_reason, error)}"""
    d = os.path.join(root, name)
    os.makedirs(d)
    json.dump({"label": name, "condition": "test", "model_settings": None, "rate": 1.0, "send_s": 40, "warmup_s": 10,
               "rampup_s": 2, "connections": 30, "read_timeout_ms": 20000, "jmeter_start_ms": START,
               "jobs_read_ms": START + 60_000}, open(os.path.join(d, "params.json"), "w"))
    json.dump({"exit": 0, "end_of_run": True, "planned_s": 60}, open(os.path.join(d, "jmeter_status.json"), "w"))
    with open(os.path.join(d, "results.jtl"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["timeStamp", "elapsed", "label", "responseCode", "success", "c_event", "c_code", "c_degraded", "c_jobid"])
        for i, (event, code, jobid) in enumerate(questions):
            w.writerow([START + 15_000 + i * 500, 1500, "ask", code or event, "true" if event == "answer" else "false",
                        event, code, "false" if event == "answer" else "", jobid or ""])
        for label, at_s, elapsed in more_rows:
            w.writerow([START + at_s * 1000, elapsed, label, "200", "true", "answer", "200", "false", "job-of-" + label])
    if jobs is not None:
        with open(os.path.join(d, "jobs.csv"), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["job_id", "kind", "status", "degraded", "fallback_reason", "error", "llm_calls", "retries", "tokens_in",
                        "tokens_out", "cost_usd", "created_ms", "started_ms", "finished_ms"])
            for jobid, status in jobs:
                done = status in ("done", "failed")
                why = (reasons or {}).get(jobid, ("", ""))
                w.writerow([jobid, "ask", status, "t" if why[0] else "f", why[0], why[1], 1 if done else 0, 0, 400 if done else 0, 80 if done else 0,
                            COST if done else 0, START + 15_000, START + 15_100 if status != "queued" else "",
                            START + 16_400 if done else ""])
    return d


def summarize(d):
    subprocess.run([sys.executable, os.path.join(HERE, "summarize_concierge.py"), d], capture_output=True, text=True)
    p = os.path.join(d, "summary.json")
    s = json.load(open(p)) if os.path.exists(p) else {}
    return s, open(os.path.join(d, "summary.md")).read() if os.path.exists(os.path.join(d, "summary.md")) else ""


def main():
    root = tempfile.mkdtemp(prefix="concierge_summary_test_")
    answered = [("answer", "200", "job-%d" % i) for i in range(4)]
    cases = [
        # name, measured questions, job rows, expected (provisional, missing, unfinished, cost per 1,000 or None)
        ("complete", answered, [("job-%d" % i, "done") for i in range(4)], (False, 0, 0, 0.4)),
        ("one_row_missing", answered, [("job-%d" % i, "done") for i in range(3)], (True, 1, 0, 0.3)),
        ("no_job_rows_read", answered, None, (True, 4, 0, None)),
        ("one_job_running", answered, [("job-0", "done"), ("job-1", "done"), ("job-2", "done"), ("job-3", "running")], (True, 0, 1, 0.3)),
        ("no_final_reply", answered[:3] + [("no-reply", "", None)], [("job-%d" % i, "done") for i in range(3)], (True, 1, 0, 0.3)),
        ("refused_is_not_expected", answered[:3] + [("error", "503", None)], [("job-%d" % i, "done") for i in range(3)], (False, 0, 0, 0.4)),
    ]
    passed = 0
    dirs = {}
    for name, questions, jobs, (want_prov, want_missing, want_unfinished, want_cost) in cases:
        d = make_run(root, name, questions, jobs)
        dirs[name] = d
        s, md = summarize(d)
        j = s.get("jobs", {})
        got = (j.get("cost_provisional"), (j.get("missing") or {}).get("total"), (j.get("unfinished") or {}).get("total", 0),
               j.get("cost_per_1000_questions_usd"))
        want = (want_prov, want_missing, want_unfinished, want_cost)
        text_ok = ("PROVISIONAL" in md) == want_prov and (not want_missing or ("%d of" % want_missing) in md and "missing" in md)
        if got == want and text_ok:
            passed += 1
            print("PASS  %s" % name)
        else:
            print("FAIL  %s: got provisional/missing/unfinished/cost %s, want %s%s" % (name, got, want, "" if text_ok else "; summary.md text wrong"))
    # the comparison marks the provisional cost and shows the missing rows
    out = subprocess.run([sys.executable, os.path.join(HERE, "compare_concierge.py"), dirs["complete"], dirs["one_row_missing"]],
                         capture_output=True, text=True).stdout
    cost_line = next((l for l in out.splitlines() if l.startswith("| cost per 1,000 questions")), "")
    missing_line = next((l for l in out.splitlines() if l.startswith("| job rows missing")), "")
    ok = "PROVISIONAL" in cost_line and "1 missing" in cost_line and cost_line.count("PROVISIONAL") == 1 and "| 0 | 1 |" in missing_line
    passed += ok
    print("%s  comparison marks it" % ("PASS" if ok else "FAIL"))

    # rows after the load (post_*) and any recap are not load questions: the numbers must not change
    d = make_run(root, "with_post_rows", answered, [("job-%d" % i, "done") for i in range(4)],
                 [("post_first_question", 20, 9000), ("post_followup", 20, 9000), ("post_recap", 20, 9000), ("recap", 20, 9000)])
    s, _ = summarize(d)
    same = summarize(dirs["complete"])[0]
    ok = bool(s) and all(s.get(k) == same.get(k) for k in ("questions", "outcomes", "time_to_final_reply_ms", "jobs"))
    passed += ok
    print("%s  post_* and recap rows are not in the load numbers" % ("PASS" if ok else "FAIL"))

    # why answers were degraded and jobs failed, from the job rows
    d = make_run(root, "reasons", answered, [("job-0", "done"), ("job-1", "done"), ("job-2", "done"), ("job-3", "failed")],
                 reasons={"job-0": ("llm_timeout", ""), "job-1": ("llm_timeout", ""), "job-3": ("", "sla_expired_in_queue")})
    s, md = summarize(d)
    out = subprocess.run([sys.executable, os.path.join(HERE, "compare_concierge.py"), dirs["complete"], d], capture_output=True, text=True).stdout
    line = next((l for l in out.splitlines() if l.startswith("| job rows: reasons")), "")
    ok = (s.get("jobs", {}).get("reasons") == {"degraded: llm_timeout": 2, "failed: sla_expired_in_queue": 1}
          and "degraded: llm_timeout 2" in md and "sla_expired_in_queue 1" in line)
    passed += ok
    print("%s  reasons of degraded and failed jobs" % ("PASS" if ok else "FAIL"))
    total = len(cases) + 3
    print("%d of %d cases passed (test folders in %s)" % (passed, total, root))
    if passed == total:
        subprocess.run(["rm", "-rf", root])
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
