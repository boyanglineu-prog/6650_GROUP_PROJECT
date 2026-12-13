#!/usr/bin/env python3
"""
Table of a step-up test (run_steps.sh): one row per step with the target and achieved rate, errors, response times and
the checks, and the capacity = the highest step that kept up (achieved >= 95% of the target, errors <= 1%,
p99 <= --max-p99) with all data checks passed. Writes steps.md and steps.json in the folder.

  python3 summarize_steps.py results/<label>_<time> [--max-p99 1000]
  python3 summarize_steps.py <folder> --over-capacity <step folder>    (exit 0 if that step is over capacity; used by run_steps.sh)
"""
import argparse
import glob
import json
import os


def step_row(folder, max_p99):
    s = json.load(open(os.path.join(folder, "summary.json")))
    c = json.load(open(os.path.join(folder, "checks.json"))) if os.path.exists(os.path.join(folder, "checks.json")) else {"verdict": "?"}
    t = s["steady"].get("TOTAL", {})
    target, achieved = s.get("target_rps") or 0, s.get("achieved_rps") or 0
    row = {"step": os.path.basename(folder), "target_rps": target, "achieved_rps": achieved,
           "error_pct": t.get("error_pct"), "p50_ms": t.get("p50_ms"), "p95_ms": t.get("p95_ms"), "p99_ms": t.get("p99_ms"),
           "p95_by_label": {k: v["p95_ms"] for k, v in s["steady"].items() if k != "TOTAL"},
           "checks": "INCOMPLETE" if c.get("incomplete") else c["verdict"]}
    row["kept_up"] = bool(target and achieved >= 0.95 * target and (t.get("error_pct") or 0) <= 1.0
                          and (t.get("p99_ms") or 0) <= max_p99)
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--max-p99", type=float, default=1000)
    ap.add_argument("--over-capacity")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    if a.over_capacity:
        raise SystemExit(0 if not step_row(a.over_capacity, a.max_p99)["kept_up"] else 1)

    rows = [step_row(f, a.max_p99) for f in glob.glob(os.path.join(a.folder, "step_*"))
            if os.path.exists(os.path.join(f, "summary.json"))]
    rows.sort(key=lambda r: r["target_rps"])
    good = [r for r in rows if r["kept_up"] and r["checks"] == "PASS"]
    capacity = good[-1]["achieved_rps"] if good else None
    labels = sorted({l for r in rows for l in r["p95_by_label"]})
    lines = ["Step-up test: steady state of each step. Kept up = achieved >= 95%% of target, errors <= 1%%, p99 <= %g ms." % a.max_p99,
             "", "| target/s | achieved/s | errors | p50 | p95 | p99 | %s | kept up | checks |" % " | ".join("p95 " + l for l in labels),
             "|" + "---|" * (8 + len(labels))]
    for r in rows:
        lines.append("| %g | %.1f | %.2f%% | %s | %s | %s | %s | %s | %s |" % (
            r["target_rps"], r["achieved_rps"], r["error_pct"] or 0, r["p50_ms"], r["p95_ms"], r["p99_ms"],
            " | ".join(str(r["p95_by_label"].get(l, "")) for l in labels), "yes" if r["kept_up"] else "NO", r["checks"]))
    lines += ["", "Capacity (highest step that kept up with all checks passed): %s" %
              ("%.1f requests/s" % capacity if capacity else "none of the steps")]
    text = "\n".join(lines) + "\n"
    if not a.quiet:
        print(text, end="")
    open(os.path.join(a.folder, "steps.md"), "w").write(text)
    json.dump({"max_p99_ms": a.max_p99, "capacity_rps": capacity, "steps": rows},
              open(os.path.join(a.folder, "steps.json"), "w"), indent=2)


if __name__ == "__main__":
    main()
