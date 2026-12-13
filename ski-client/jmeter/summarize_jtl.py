#!/usr/bin/env python3
"""
Summarizes a JMeter results file (CSV .jtl) into the numbers of the report (restored from the removed
load-tests/summarize_jtl.py and extended).

  python3 summarize_jtl.py results.jtl [--warmup SECONDS] [--target-rate RPS] [--out-md summary.md] [--out-json summary.json]

Steady state (the first --warmup seconds dropped): per request label and in total, the samples, errors, throughput,
mean and p50/p95/p99/max response time (nearest-rank percentiles), and the response codes.
Whole run (warm-up included, because every accepted swipe must reach the database): samples and codes per label,
the accepted swipes ("POST swipe" answered 201), the 429s, and the answers with wrong content (assertion messages
that start with "WRONG DATA", see assert_*.groovy). Lines that cannot be read (a cut-off last line) are counted, not used.
"""
import argparse
import csv
import json
import math
from collections import Counter, defaultdict

SWIPE_LABEL = "POST swipe"


def pct(sorted_values, p):
    return sorted_values[max(0, math.ceil(p * len(sorted_values)) - 1)]


def stats(rows):
    el = sorted(r["elapsed"] for r in rows)
    start = min(r["ts"] for r in rows)
    end = max(r["ts"] + r["elapsed"] for r in rows)
    span = max((end - start) / 1000.0, 0.001)
    errors = sum(1 for r in rows if not r["ok"])
    return {"samples": len(rows), "errors": errors, "error_pct": round(100.0 * errors / len(rows), 3),
            "rps": round(len(rows) / span, 1), "mean_ms": round(sum(el) / len(el), 1), "p50_ms": pct(el, .50),
            "p95_ms": pct(el, .95), "p99_ms": pct(el, .99), "max_ms": el[-1],
            "codes": dict(sorted(Counter(r["code"] for r in rows).items()))}


def summarize(jtl, warmup=0.0, target_rate=None):
    rows, bad_rows = [], 0
    with open(jtl, newline="") as f:
        for r in csv.DictReader(f):
            # a JMeter that was killed can leave its last line cut off: count such lines (check_run.py flags them)
            try:
                if None in r or None in r.values() or r["success"] not in ("true", "false"):
                    raise ValueError("missing or extra columns")   # None: fewer (or more) columns than the header
                rows.append({"ts": int(r["timeStamp"]), "elapsed": int(r["elapsed"]), "label": r["label"],
                             "code": r["responseCode"], "ok": r["success"] == "true", "msg": r.get("failureMessage") or ""})
            except (KeyError, TypeError, ValueError):
                bad_rows += 1
    if not rows:
        raise SystemExit("no samples in " + jtl)
    t0 = min(r["ts"] for r in rows)
    steady = [r for r in rows if r["ts"] - t0 >= warmup * 1000]

    whole = {}
    for label in sorted({r["label"] for r in rows}):
        rs = [r for r in rows if r["label"] == label]
        whole[label] = {"samples": len(rs), "failures": sum(1 for r in rs if not r["ok"]),
                        "codes": dict(sorted(Counter(r["code"] for r in rs).items()))}
    wrong = [r for r in rows if r["msg"].startswith("WRONG DATA")]
    other_failures = Counter(r["msg"] or ("HTTP " + r["code"]) for r in rows if not r["ok"] and not r["msg"].startswith("WRONG DATA"))

    out = {
        "jtl": jtl, "warmup_s": warmup, "target_rps": target_rate, "bad_rows": bad_rows,
        "run_s": round((max(r["ts"] + r["elapsed"] for r in rows) - t0) / 1000.0, 1),
        "whole_run": whole,
        "total_samples": len(rows),
        "total_failures": sum(1 for r in rows if not r["ok"]),
        "accepted_swipes": sum(1 for r in rows if r["label"] == SWIPE_LABEL and r["code"] == "201"),
        "http_429": sum(1 for r in rows if r["code"] == "429"),
        "wrong_data": len(wrong),
        "wrong_data_examples": sorted({r["msg"] for r in wrong})[:5],
        "other_failure_examples": [m for m, _ in other_failures.most_common(5)],
        "steady": {},
    }
    if steady:
        by_label = defaultdict(list)
        for r in steady:
            by_label[r["label"]].append(r)
        out["steady"] = {label: stats(rs) for label, rs in sorted(by_label.items())}
        out["steady"]["TOTAL"] = stats(steady)
        out["achieved_rps"] = out["steady"]["TOTAL"]["rps"]
    return out


def markdown(s):
    lines = ["Steady state: first %g s dropped as warm-up. Times in ms; throughput in requests/s%s." %
             (s["warmup_s"], ", target %g/s" % s["target_rps"] if s["target_rps"] else ""), "",
             "| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for label, b in s["steady"].items():
        name = "**all**" if label == "TOTAL" else label
        lines.append("| %s | %d | %d (%.2f%%) | %.1f | %.1f | %d | %d | %d | %d | %s |" % (
            name, b["samples"], b["errors"], b["error_pct"], b["rps"], b["mean_ms"], b["p50_ms"], b["p95_ms"],
            b["p99_ms"], b["max_ms"], ", ".join("%s: %d" % kv for kv in b["codes"].items())))
    if s["bad_rows"]:
        lines += ["", "**%d unreadable lines in the results file (cut off: JMeter did not finish writing).**" % s["bad_rows"]]
    lines += ["", "Whole run (warm-up included), %.0f s: %d samples, %d failed; accepted swipes (201): %d; "
              "429 answers: %d; answers with wrong data: %d." % (s["run_s"], s["total_samples"], s["total_failures"],
                                                               s["accepted_swipes"], s["http_429"], s["wrong_data"])]
    for m in s["wrong_data_examples"]:
        lines.append("- " + m)
    if s["other_failure_examples"]:
        lines.append("Most common other failures: " + "; ".join(s["other_failure_examples"]))
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("jtl")
    ap.add_argument("--warmup", type=float, default=0.0)
    ap.add_argument("--target-rate", type=float)
    ap.add_argument("--out-md")
    ap.add_argument("--out-json")
    a = ap.parse_args()
    s = summarize(a.jtl, a.warmup, a.target_rate)
    text = markdown(s)
    print(text, end="")
    if a.out_md:
        with open(a.out_md, "w") as f:
            f.write(text)
    if a.out_json:
        with open(a.out_json, "w") as f:
            json.dump(s, f, indent=2)
            f.write("\n")


if __name__ == "__main__":
    main()
