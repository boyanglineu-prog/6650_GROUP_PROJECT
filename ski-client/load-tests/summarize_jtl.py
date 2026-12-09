#!/usr/bin/env python3
"""
Summarizes a JMeter results file (results.jtl, CSV) into the numbers of the report: per request label and overall,
the samples, errors (by response code), throughput, mean and p50/p95/p99/max response time.

  python3 summarize_jtl.py results.jtl [--skip SECONDS] [--out summary.md]

--skip drops the first SECONDS of the run (the ramp-up, while the users are still starting), so the numbers are of the
steady state. A fallback answer (still an answer for the user) is counted in two ways: an HTTP concierge label that ends in
" [degraded]", or, in the WebSocket plan, one sample labelled "degraded answer (marker)" per degraded answer. The question
rows are "POST /concierge ..." (HTTP) and "ask over WebSocket" (one sample per question, from sending it to the answer);
the other rows of the WebSocket plan (opening the connection, the greeting) are listed but are not counted as questions.
"""
import argparse
import csv
from collections import Counter, defaultdict

ap = argparse.ArgumentParser()
ap.add_argument("jtl")
ap.add_argument("--skip", type=float, default=0.0)
ap.add_argument("--out")
a = ap.parse_args()

rows = []
with open(a.jtl, newline="") as f:
    for r in csv.DictReader(f):
        rows.append((int(r["timeStamp"]), int(r["elapsed"]), r["label"], r["responseCode"], r["success"] == "true"))
if not rows:
    raise SystemExit("no samples in " + a.jtl)
t0 = min(r[0] for r in rows)
rows = [r for r in rows if (r[0] - t0) / 1000.0 >= a.skip]
if not rows:
    raise SystemExit("no samples left after --skip")


def pct(sorted_values, p):
    return sorted_values[min(len(sorted_values) - 1, int(p * len(sorted_values)))]


def block(name, rs):
    el = sorted(r[1] for r in rs)
    span = (max(r[0] + r[1] for r in rs) - min(r[0] for r in rs)) / 1000.0 or 1.0
    codes = Counter(r[3] for r in rs)
    errors = sum(1 for r in rs if not r[4])
    return (f"| {name} | {len(rs)} | {errors} ({100.0 * errors / len(rs):.2f}%) | {len(rs) / span:.1f} | "
            f"{sum(el) / len(el):.0f} | {pct(el, .50)} | {pct(el, .95)} | {pct(el, .99)} | {el[-1]} | {dict(codes)} |")


by_label = defaultdict(list)
for r in rows:
    by_label[r[2]].append(r)
lines = [f"Steady state (first {a.skip:g} s skipped). Response times in ms; throughput in requests/s.", "",
         "| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | response codes |",
         "|---|---|---|---|---|---|---|---|---|---|"]
lines += [block(k, v) for k, v in sorted(by_label.items())]
questions = [r for r in rows if r[2].startswith("POST /concierge") or r[2].startswith("ask over WebSocket")]
lines.append(block("**all questions**" if questions else "**all**", questions or rows))
if questions:
    degraded = sum(1 for r in questions if r[2].endswith("[degraded]")) + sum(1 for r in rows if r[2].startswith("degraded answer (marker)"))
    lines += ["", f"Degraded (fallback) answers: {degraded} of {len(questions)} ({100.0 * degraded / len(questions):.1f}%)."]
text = "\n".join(lines)
print(text)
if a.out:
    with open(a.out, "w") as f:
        f.write(text + "\n")
