#!/usr/bin/env python3
"""
Compares JMeter runs with and without backups (run folders of run_impact.sh).

  python3 impact_report.py RUN_DIR [RUN_DIR ...] [--after 10] [--title TEXT] [--out-md F] [--out-json F] [--per-second-csv F]

For every run, from jmeter/results.jtl (the samples) and windows.json (when each backup started and ended):
  - the whole measured window (after the warm-up, as summarize_jtl.py counts it);
  - "during": requests sent while a backup was running. In a run without backups: the same seconds of the measured
    window (each backup's average start and length in the runs with backups), so like is compared with like;
  - "after": the --after seconds following each of those windows; "rest": everything else in the measured window.
Response times are JMeter's elapsed times; percentiles are nearest-rank. Pooled rows put the requests of all runs of one
kind together. Correlation only: a difference in the same seconds of comparable runs, not a measured cause.
"""
import argparse
import csv
import glob
import json
import math
import os
import re
import sys


def pct(v, p):
    return v[max(0, math.ceil(p / 100 * len(v)) - 1)] if v else None


def stats(samples, seconds):
    el = sorted(s[1] for s in samples)
    n = len(el)
    return {"requests": n, "seconds": round(seconds, 1), "rps": round(n / seconds, 1) if seconds else None,
            "mean_ms": round(sum(el) / n, 1) if n else None, "p50_ms": pct(el, 50), "p95_ms": pct(el, 95),
            "p99_ms": pct(el, 99), "max_ms": el[-1] if el else None, "errors": sum(1 for s in samples if not s[3])}


def load_jtl(path):
    rows = []
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            try:
                rows.append((int(r["timeStamp"]), int(r["elapsed"]), r["label"], r["success"] == "true"))
            except (KeyError, TypeError, ValueError):
                pass   # a damaged line; check_run.py flags those runs as incomplete
    return rows


def backup_details(run_dir, b):
    """pg_dump seconds, bytes and the restore check of one backup, from the logs in the run folder."""
    d = {"dump_s": None, "bytes": None, "restore": None, "recovery_s": None}
    log = os.path.join(run_dir, "backup_%d.log" % b["n"])
    if os.path.exists(log):
        m = re.search(r"done: (\d+) bytes, pg_dump ([\d.]+)s", open(log).read())
        if m:
            d["bytes"], d["dump_s"] = int(m.group(1)), float(m.group(2))
    if b.get("name"):
        for rep in glob.glob(os.path.join(run_dir, "restores", b["name"] + "_restore_*", "restore_report.json")):
            r = json.load(open(rep))
            d["restore"], d["recovery_s"] = r["verdict"], r["times_s"]["recovery_total"]
    return d


def validate_run(directory, window, checks):
    if window.get("run_mixed_exit") != 0 or checks.get("verdict") != "PASS" or checks.get("incomplete"):
        sys.exit(f"{directory}: JMeter did not finish with passing checks; excluded from comparison")
    if not window["with_backup"]:
        return
    recorded = window["backups"]
    planned = window["backup_at_s"]
    names = {b.get("name") for b in recorded}
    if (not planned or [b["at_s"] for b in recorded] != planned or len(names) != len(planned)
            or not all(names) or any(b.get("exit") != 0 for b in recorded)):
        sys.exit(f"{directory}: scheduled backups missing, unidentified or failed")
    check = window.get("backup_check")
    if check is not None and check.get("verdict") != "PASS":
        sys.exit(f"{directory}: backup check did not pass")
    # Earlier runs recorded individual restore exits before the combined backup_check was added.
    restores = window.get("restores", [])
    required = bool(restores) or (check or {}).get("restored_and_passed") is not None
    if required and (len(restores) != len(names) or {r["backup"] for r in restores} != names
                     or any(r.get("exit") != 0 for r in restores)):
        sys.exit(f"{directory}: missing or failed restore check")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--after", type=float, default=10.0, help="seconds after each backup counted as 'after'")
    ap.add_argument("--title", default="Backup impact")
    ap.add_argument("--out-md")
    ap.add_argument("--out-json")
    ap.add_argument("--per-second-csv")
    a = ap.parse_args()

    runs = []
    for d in a.runs:
        w = json.load(open(os.path.join(d, "windows.json")))
        checks = os.path.join(d, "jmeter", "checks.json")
        result = json.load(open(checks)) if os.path.exists(checks) else {}
        validate_run(d, w, result)
        runs.append({"dir": d, "w": w, "rows": load_jtl(os.path.join(d, "jmeter", "results.jtl")),
                     "checks": result["verdict"]})
    with_b = [r for r in runs if r["w"]["with_backup"]]
    without = [r for r in runs if not r["w"]["with_backup"]]

    # each backup's average start (from the measured window's start) and length in the runs with backups
    typical = {}
    for r in with_b:
        for b in r["w"]["backups"]:
            typical.setdefault(b["n"], []).append((b["start_ms"] - r["w"]["measure_start_ms"], b["end_ms"] - b["start_ms"]))
    typical = {n: (sum(x[0] for x in v) / len(v), sum(x[1] for x in v) / len(v)) for n, v in typical.items()}

    out_runs, pooled = [], {"with": {"during": [], "after": [], "rest": [], "secs": [0, 0, 0]},
                            "without": {"during": [], "after": [], "rest": [], "secs": [0, 0, 0]}}
    per_second = []
    for r in runs:
        w, rows = r["w"], r["rows"]
        if not rows:
            sys.exit("no samples in %s" % r["dir"])
        t0 = min(x[0] for x in rows)
        steady = [x for x in rows if x[0] - t0 >= w["warmup_s"] * 1000]
        end = max(x[0] for x in steady)
        if w["with_backup"]:
            wins = [(b["start_ms"], b["end_ms"]) for b in w["backups"]]
        else:
            wins = [(w["measure_start_ms"] + int(s), w["measure_start_ms"] + int(s + l)) for _, (s, l) in sorted(typical.items())]
        after = [(e, e + int(a.after * 1000)) for _, e in wins]
        inside = lambda ts, ws: any(s <= ts <= e for s, e in ws)
        during_s = [x for x in steady if inside(x[0], wins)]
        after_s = [x for x in steady if not inside(x[0], wins) and inside(x[0], after)]
        rest_s = [x for x in steady if not inside(x[0], wins) and not inside(x[0], after)]
        whole_secs = (end - (t0 + w["warmup_s"] * 1000)) / 1000
        d_secs = sum(e - s for s, e in wins) / 1000
        a_secs = len(wins) * a.after
        kind = "with" if w["with_backup"] else "without"
        for key, part, secs in (("during", during_s, d_secs), ("after", after_s, a_secs), ("rest", rest_s, whole_secs - d_secs - a_secs)):
            pooled[kind][key] += part
        pooled[kind]["secs"] = [p + q for p, q in zip(pooled[kind]["secs"], (d_secs, a_secs, whole_secs - d_secs - a_secs))]
        by_label = {}
        for lab in sorted({x[2] for x in steady}):
            by_label[lab] = {"during": stats([x for x in during_s if x[2] == lab], d_secs),
                             "same_run_rest": stats([x for x in rest_s if x[2] == lab], whole_secs - d_secs - a_secs)}
        out_runs.append({
            "label": w["label"], "with_backup": w["with_backup"], "checks": r["checks"], "run_mixed_exit": w["run_mixed_exit"],
            "whole": stats(steady, whole_secs), "during": stats(during_s, d_secs), "after": stats(after_s, a_secs),
            "rest": stats(rest_s, whole_secs - d_secs - a_secs), "by_label": by_label,
            "windows_s_from_measure_start": [[round((s - w["measure_start_ms"]) / 1000, 2), round((e - w["measure_start_ms"]) / 1000, 2)] for s, e in wins],
            "backups": [dict(b, job_s=round((b["end_ms"] - b["start_ms"]) / 1000, 1), **backup_details(r["dir"], b)) for b in w["backups"]],
        })
        # per second of the measured window: requests, errors, p50, p99, and whether a backup (or its stand-in) ran
        ms0 = w["measure_start_ms"]
        buckets = {}
        for x in steady:
            buckets.setdefault((x[0] - ms0) // 1000, []).append(x)
        for sec in sorted(buckets):
            el = sorted(x[1] for x in buckets[sec])
            per_second.append([w["label"], kind, sec, len(el), sum(1 for x in buckets[sec] if not x[3]), pct(el, 50), pct(el, 99),
                               int(any(s <= ms0 + sec * 1000 + 999 and e >= ms0 + sec * 1000 for s, e in wins))])

    pooled_out = {k: {part: stats(pooled[k][part], pooled[k]["secs"][i]) for i, part in enumerate(("during", "after", "rest"))}
                  for k in ("with", "without") if (with_b if k == "with" else without)}
    pooled_labels = {}
    for k, group in (("with", with_b), ("without", without)):
        for lab in sorted({x[2] for x in pooled[k]["during"]}):
            pooled_labels.setdefault(lab, {})[k] = stats([x for x in pooled[k]["during"] if x[2] == lab], pooled[k]["secs"][0])
    result = {"title": a.title, "after_s": a.after, "typical_backup_windows": {str(n): {"start_s": round(s / 1000, 2), "length_s": round(l / 1000, 2)}
                                                                             for n, (s, l) in typical.items()},
              "runs": out_runs, "pooled": pooled_out, "pooled_during_by_label": pooled_labels}

    def row(name, s):
        f = lambda v: "-" if v is None else v
        return "| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (name, s["seconds"], s["requests"], f(s["rps"]), f(s["mean_ms"]),
                                                                    f(s["p50_ms"]), f(s["p95_ms"]), f(s["p99_ms"]), f(s["max_ms"]), s["errors"])
    head = ["| | seconds | requests | req/s | mean ms | p50 | p95 | p99 | max | errors |", "|---|---|---|---|---|---|---|---|---|---|"]
    md = ["# %s" % a.title, ""]
    md += ["## Same seconds, with and without a backup (all runs of each kind together)", "",
           "\"during\": requests sent while a backup ran; in the runs without backups, the same seconds of the measured window. "
           "\"after\": the %g s after each of those windows. \"rest\": the remainder of the measured window." % a.after, ""] + head
    for k in ("without", "with"):
        if k in pooled_out:
            for part in ("during", "after", "rest"):
                md.append(row("%s backups: %s" % (k, part), pooled_out[k][part]))
    md += ["", "## By request type, during the backups (or the same seconds)", "",
           "| request | backups | requests | mean ms | p50 | p95 | p99 | max | errors |", "|---|---|---|---|---|---|---|---|---|"]
    for lab, by in pooled_labels.items():
        for k in ("without", "with"):
            if k in by:
                s = by[k]
                md.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (lab, k, s["requests"], s["mean_ms"], s["p50_ms"], s["p95_ms"],
                                                                            s["p99_ms"], s["max_ms"], s["errors"]))
    md += ["", "## Each run", ""] + head
    for r, run in zip(out_runs, runs):
        w = run["w"]
        kind = "no backup"
        if r["with_backup"]:
            restored = sum(1 for x in w.get("restores", []) if x["exit"] == 0)
            kind = "with backups, %d of %d restored" % (restored, len(w["backup_at_s"]))
            if (w.get("backup_check") or {}).get("verdict") == "FAIL":
                kind += ", backup check FAIL"
        tag = "%s (%s, checks %s)" % (r["label"], kind, r["checks"] or "?")
        md.append(row(tag + ": whole measured window", r["whole"]))
        md.append(row(tag + ": during", r["during"]))
        md.append(row(tag + ": after", r["after"]))
        md.append(row(tag + ": rest", r["rest"]))
    md += ["", "## The backups", "", "| run | backup | started at (s into the measured window) | job s | pg_dump s | dump bytes | restore check | recovery s |",
           "|---|---|---|---|---|---|---|---|"]
    for r in out_runs:
        for b, win in zip(r["backups"], r["windows_s_from_measure_start"]):
            md.append("| %s | %s | %s | %s | %s | %s | %s | %s |" % (r["label"], b.get("name") or b["n"], win[0], b["job_s"], b["dump_s"],
                                                                   b["bytes"], b["restore"] or "-", b["recovery_s"] or "-"))
    text = "\n".join(md) + "\n"
    if a.out_md:
        open(a.out_md, "w").write(text)
    if a.out_json:
        json.dump(result, open(a.out_json, "w"), indent=2)
    if a.per_second_csv:
        with open(a.per_second_csv, "w", newline="") as f:
            wr = csv.writer(f)
            wr.writerow(["run", "backups", "second", "requests", "errors", "p50_ms", "p99_ms", "backup_running"])
            wr.writerows(per_second)
    print(text)


if __name__ == "__main__":
    main()
