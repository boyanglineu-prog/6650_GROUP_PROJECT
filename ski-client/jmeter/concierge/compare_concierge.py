#!/usr/bin/env python3
"""
Side-by-side comparison of concierge runs (folders of run_concierge.sh), one column per run, e.g. the healthy, slow and
rate-limited model conditions:

  python3 compare_concierge.py ../results/concierge_healthy_1_* ../results/concierge_slow_1_* ../results/concierge_limited_1_* \
      --out-md comparison.md --out-json comparison.json

Rows: the outcomes; the time from sending a question to its final reply (all replies, and answers only); the queue
depth; the server-side queue wait and agent work; model calls, retries and cost per 1,000 questions. A cost is marked
PROVISIONAL when expected job rows were missing or some jobs were still queued or running when the run read its job rows
(the final cost is at least that), and unknown when no job row was read.
The runs should differ only in the model condition: a warning lists any other setting that differs (rate, length,
connections, read timeout, the questions file, the app or agent version, the target).
--example puts a banner on top: the runs were made from sample data, not measured on the agent and the mock model.
"""
import argparse
import json
import os
import sys


def load(run):
    def j(name):
        p = os.path.join(run, name)
        return json.load(open(p)) if os.path.exists(p) else {}
    return {"dir": run, "params": j("params.json"), "summary": j("summary.json"), "checks": j("checks.json"), "run": j("run.json")}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--title", default="Concierge: model conditions side by side")
    ap.add_argument("--example", action="store_true", help="label the comparison as an example made from sample data")
    ap.add_argument("--out-md")
    ap.add_argument("--out-json")
    a = ap.parse_args()
    runs = [load(r.rstrip("/")) for r in a.runs]
    for r in runs:
        if not r["summary"] or not r["params"]:
            sys.exit("%s: no summary.json/params.json (not a finished run_concierge.sh folder)" % r["dir"])

    # ---- are the runs comparable?
    same = {"rate (questions/s)": lambda r: r["params"].get("rate"), "sending time (s)": lambda r: r["params"].get("send_s"),
            "warm-up (s)": lambda r: r["params"].get("warmup_s"), "connections": lambda r: r["params"].get("connections"),
            "read timeout (ms)": lambda r: r["params"].get("read_timeout_ms"),
            "questions file": lambda r: (r["run"].get("questions") or {}).get("sha256"),
            "app version": lambda r: r["run"].get("app_commit"), "agent version": lambda r: r["run"].get("agent_commit"),
            "target": lambda r: (r["run"].get("target") or {}).get("label")}
    differ = [k for k, get in same.items() if len({json.dumps(get(r)) for r in runs}) > 1]

    def pct(part, whole):
        return "%.1f%%" % (100.0 * part / whole) if whole else "-"

    def ms(d, *keys):
        return " / ".join("-" if not d or d.get(k) is None else "{:,}".format(int(d[k])) for k in keys)

    rows = []

    def row(name, get):
        rows.append([name] + [get(r) for r in runs])

    S = lambda r: r["summary"]
    oc = lambda r, *names: sum(v for k, v in S(r)["outcomes"].items() if k in names or any(k.startswith(n + " ") for n in names))
    row("model condition", lambda r: "**%s**" % S(r)["condition"])
    row("model settings", lambda r: S(r).get("model_settings") or "-")
    row("questions measured (sent/s, target)", lambda r: "%d (%s/s, %g)" % (S(r)["questions"], S(r)["rate_sent"], S(r)["rate_target"]))
    row("answered", lambda r: pct(oc(r, "answer", "answer, degraded"), S(r)["questions"]))
    row("of all: degraded answers", lambda r: pct(oc(r, "answer, degraded"), S(r)["questions"]))
    row("of all: timeouts (504)", lambda r: pct(oc(r, "timeout"), S(r)["questions"]))
    row("of all: failed (502)", lambda r: pct(oc(r, "failed"), S(r)["questions"]))
    row("of all: refused (400/429/503)", lambda r: pct(oc(r, "refused"), S(r)["questions"]))
    row("of all: no final reply", lambda r: pct(oc(r, "no final reply", "wrong reply", "unexpected reply"), S(r)["questions"]))
    row("time to final reply, all (ms) p50 / p95 / p99", lambda r: ms(S(r)["time_to_final_reply_ms"]["all final replies"], "p50", "p95", "p99"))
    row("time to final reply, answers (ms) p50 / p95 / p99", lambda r: ms(S(r)["time_to_final_reply_ms"]["answers"], "p50", "p95", "p99"))
    row("time to final reply, max (ms)", lambda r: ms(S(r)["time_to_final_reply_ms"]["all final replies"], "max"))
    row("queue depth, measured window: max / mean", lambda r: "%s / %s" % (S(r)["queue_depth"].get("measured_max", "-"), S(r)["queue_depth"].get("measured_mean", "-")))
    row("queue depth at the end", lambda r: str(S(r)["queue_depth"].get("at_end", "-")))
    J = lambda r: S(r)["jobs"]
    row("queue wait (ms) p50 / p95", lambda r: ms(J(r).get("queue_wait_ms"), "p50", "p95") if J(r).get("found") else "-")
    row("agent work (ms) p50 / p95", lambda r: ms(J(r).get("agent_work_ms"), "p50", "p95") if J(r).get("found") else "-")
    row("job rows: degraded (incl. answers that came after the user's timeout)",
        lambda r: pct(J(r)["degraded"], J(r)["found"]) if J(r).get("found") else "-")
    row("job rows: reasons of degraded and failed", lambda r: ", ".join("%s %d" % kv for kv in sorted(
        (J(r).get("reasons") or {}).items(), key=lambda kv: -kv[1])) or "-")
    row("model calls per question (retries)", lambda r: "%.2f (%.2f)" % (J(r)["llm_calls"] / J(r)["found"], J(r)["retries"] / J(r)["found"]) if J(r).get("found") else "-")

    def cost(r):
        j = J(r)
        missing = (j.get("missing") or {}).get("total", 0)
        unfinished = (j.get("unfinished") or {}).get("total", 0)
        if j.get("cost_per_1000_questions_usd") is None:
            return "unknown (%d expected job rows missing)" % missing if missing else "-"
        c = "$%.4f" % j["cost_per_1000_questions_usd"]
        if not (missing or unfinished or j.get("cost_provisional")):
            return c
        why = ", ".join(t for t in ("%d missing" % missing if missing else "", "%d unfinished" % unfinished if unfinished else "") if t)
        return "%s **PROVISIONAL** (at least; %s)" % (c, why or "see the run's summary")
    row("cost per 1,000 questions", cost)
    row("job rows expected / found", lambda r: "%s / %s" % (J(r).get("expected", "-"), J(r).get("found", "-")))
    row("job rows missing", lambda r: str((J(r).get("missing") or {}).get("total", "-")))
    row("jobs unfinished when read (queued / running)",
        lambda r: "%d / %d" % (J(r)["unfinished"]["queued"], J(r)["unfinished"]["running"]) if J(r).get("unfinished") else "-")
    row("checks (warnings)", lambda r: "%s (%d)" % (r["checks"].get("verdict", "?"),
                                                  sum(1 for c in r["checks"].get("checks", []) if c["result"] == "WARN")))

    md = ["# %s" % a.title, ""]
    if a.example:
        md += ["> **EXAMPLE, made from local SAMPLE DATA.** The test ran for real (JMeter, the WebSocket, the server, the queue and",
               "> the job rows), but the job results came from `example/sample_jobs.py`, which finishes jobs after made-up delays",
               "> that imitate the three conditions. No agent and no model ran: the numbers show the layout of the comparison, not",
               "> the concierge's performance.", ""]
    if differ:
        md += ["**Not directly comparable:** the runs differ in %s, not only in the model condition." % ", ".join(differ), ""]
    else:
        md += ["Same settings in every run (rate, length, connections, read timeout, questions, versions, target); only the "
               "model condition differs: %g questions/s for %g s, the first %g s not measured." % (
                   runs[0]["params"]["rate"], runs[0]["params"]["send_s"], runs[0]["params"]["warmup_s"]), ""]
    md += ["| | " + " | ".join(os.path.basename(r["dir"]) for r in runs) + " |", "|---" * (len(runs) + 1) + "|"]
    md += ["| %s |" % " | ".join(x) for x in rows]
    md += ["", "Shares are of the questions sent in the measured window; times run from sending a question to its final reply "
           "(nearest-rank percentiles). Queue wait = picked up - created, agent work = finished - picked up (job rows). A "
           "PROVISIONAL cost leaves out jobs whose rows were missing (no job id in the reply, or not among the rows read) or "
           "still queued or running when the run read its rows: the final cost is at least that."]
    text = "\n".join(md) + "\n"
    if a.out_md:
        open(a.out_md, "w").write(text)
    if a.out_json:
        json.dump({"title": a.title, "example": a.example, "not_comparable": differ, "runs": [r["dir"] for r in runs],
                   "rows": rows}, open(a.out_json, "w"), indent=2)
    print(text)


if __name__ == "__main__":
    main()
