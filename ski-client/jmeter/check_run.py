#!/usr/bin/env python3
"""
The pass/fail checks of one run (called by run_mixed.sh). Reads summary.json (summarize_jtl.py), preload.json and
writes.json (written by run_mixed.sh) and writes checks.md and checks.json. Exit status: 0 all passed, 1 a check failed, 3 the run is incomplete.

  python3 check_run.py <run folder> [--max-error-pct 0.1] [--min-rate-ratio 0.95]
"""
import argparse
import json
import os


def load(folder, name):
    path = os.path.join(folder, name)
    return json.load(open(path)) if os.path.exists(path) else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--max-error-pct", type=float, default=0.1)
    ap.add_argument("--min-rate-ratio", type=float, default=0.95)
    a = ap.parse_args()
    s, pre, w = load(a.folder, "summary.json"), load(a.folder, "preload.json"), load(a.folder, "writes.json")
    if s is None:
        raise SystemExit("no summary.json in " + a.folder)

    checks = []   # (name, PASS | FAIL | WARN | SKIP, detail)

    # complete = JMeter finished normally, its samples reach the planned end, and the results file is not cut off.
    # An incomplete run is reported with exit status 3: its numbers must not be used.
    st = load(a.folder, "jmeter_status.json")
    if st is None:
        problems = ["no jmeter_status.json"]
    else:
        problems = []
        planned = st["planned_s"]
        if st["exit"] != 0:
            problems.append("JMeter exit status %d" % st["exit"])
        if not st["end_of_run"]:
            problems.append("JMeter never printed 'end of run'")
        if s["run_s"] < planned - max(5.0, 0.02 * planned):
            problems.append("samples cover %.0f of the planned %d s" % (s["run_s"], planned))
        if s.get("bad_rows"):
            problems.append("%d cut-off lines in results.jtl" % s["bad_rows"])
    incomplete = bool(problems)
    checks.append(("JMeter run complete", "FAIL" if incomplete else "PASS",
                   "INCOMPLETE: " + "; ".join(problems) if incomplete else
                   "exit 0, end of run, samples cover %.0f of %d s" % (s["run_s"], st["planned_s"])))

    if pre is None:
        checks.append(("starting data in place", "FAIL", "no preload.json"))
    else:
        checks.append(("starting data in place", "PASS" if pre["ok"] else "FAIL",
                       "%s; day %d runs %d (expected %d), vertical %d (expected %d)" % (
                           pre["how"], pre["day"], pre["runs"], pre["expected_runs"], pre["vertical"], pre["expected_vertical"])))

    reads = sum(s["whole_run"].get(l, {}).get("samples", 0) for l in ("GET stats", "GET leaderboard"))
    checks.append(("reads return the expected data", "PASS" if s["wrong_data"] == 0 and reads > 0 else "FAIL",
                   "%d reads, %d with wrong data%s" % (reads, s["wrong_data"],
                                                       ("; e.g. " + s["wrong_data_examples"][0]) if s["wrong_data"] else "")))

    checks.append(("no rate limiting (429)", "PASS" if s["http_429"] == 0 else "FAIL",
                   "%d answers were 429: raise STATS_RATE_PER_SEC/RESORT_RATE_PER_SEC (and the _BURST values) on every server"
                   % s["http_429"] if s["http_429"] else "0 answers were 429"))

    err_pct = 100.0 * s["total_failures"] / s["total_samples"]
    checks.append(("errors under %g%%" % a.max_error_pct, "PASS" if err_pct < a.max_error_pct else "FAIL",
                   "%d of %d requests failed (%.3f%%)%s" % (s["total_failures"], s["total_samples"], err_pct,
                                                           ("; most common: " + s["other_failure_examples"][0]) if s["other_failure_examples"] else "")))

    if w is None:
        checks.append(("every accepted swipe reached PostgreSQL", "FAIL", "no writes.json"))
    else:
        ok = w["settled"] and w["stored_delta"] == s["accepted_swipes"]
        checks.append(("every accepted swipe reached PostgreSQL", "PASS" if ok else "FAIL",
                       "accepted (201, warm-up included) %d; stored on day %d: %d -> %d (+%d) after waiting %d s%s" % (
                           s["accepted_swipes"], w["day"], w["stored_before"], w["stored_after"], w["stored_delta"],
                           w["waited_s"], "" if w["settled"] else "; the consumer never became idle with the count matching")))
        if w.get("dlq_before") is None or w.get("dlq_after") is None:
            checks.append(("nothing dead-lettered", "SKIP", "consumer /health not readable"))
        else:
            d = w["dlq_after"] - w["dlq_before"]
            checks.append(("nothing dead-lettered", "PASS" if d == 0 else "FAIL", "dlqEvents +%d" % d))

    target = s.get("target_rps")
    if target and s.get("achieved_rps") is not None:
        ratio = s["achieved_rps"] / target
        checks.append(("target rate reached", "PASS" if ratio >= a.min_rate_ratio else "WARN",
                       "%.1f of %g requests/s in steady state (%.0f%%)" % (s["achieved_rps"], target, 100 * ratio)))

    verdict = "FAIL" if any(c[1] == "FAIL" for c in checks) else "PASS"
    lines = ["# Checks: %s%s" % (verdict, " (INCOMPLETE run: do not use its numbers)" if incomplete else ""),
             "", "| check | result | detail |", "|---|---|---|"]
    lines += ["| %s | %s | %s |" % c for c in checks]
    text = "\n".join(lines) + "\n"
    print(text, end="")
    with open(os.path.join(a.folder, "checks.md"), "w") as f:
        f.write(text)
    with open(os.path.join(a.folder, "checks.json"), "w") as f:
        json.dump({"verdict": verdict, "incomplete": incomplete,
                   "checks": [{"name": n, "result": r, "detail": d} for n, r, d in checks]}, f, indent=2)
        f.write("\n")
    raise SystemExit(3 if incomplete else 0 if verdict == "PASS" else 1)


if __name__ == "__main__":
    main()
