#!/usr/bin/env python3
"""The numbers and graphs of one load-test run.

    python scripts/analyze.py runs/<name> [--bucket-s 5] [--since TS --until TS] [--no-post-check]

Reads from the run folder:
  results.jtl          JMeter results (CSV). Optional. Rows labelled post_* are not load: they are left out of every
                       number, and a successful post_recap row is required unless --no-post-check.
  jobs-*.jsonl         the workers' job lines
  samples-*.jsonl      the workers' samples
  sample_recap*        optional: the post_recap answer, copied into the report

The measured window is the time of the JMeter load rows (or --since/--until, or everything). A job belongs to the
run when it was created inside the window.

Writes runs/<name>/report/: summary.md, summary.json, timeseries.csv, and graphs (*.png) when matplotlib is installed.
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import math
import os
import sys
from collections import Counter, defaultdict
from typing import Any, Dict, Iterable, List, Optional, Tuple

SERVED = ("done", "failed")              # outcomes of jobs that ran; the rest (duplicate, no_row, ...) are not counted
BREAKER_LEVEL = {"closed": 0, "half_open": 1, "open": 2}


class RunError(Exception):
    pass


# ---- reading ----

def read_jsonl(pattern: str) -> List[Dict[str, Any]]:
    rows = []
    for path in sorted(glob.glob(pattern)):
        with open(path, encoding="utf-8") as f:
            for n, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    print(f"warning: {path}:{n} is not JSON; skipped", file=sys.stderr)
    return rows


def read_jtl(path: str) -> List[Dict[str, Any]]:
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            try:
                start = int(r["timeStamp"]) / 1000.0
                elapsed = int(r["elapsed"])
            except (KeyError, ValueError):
                raise RunError(f"{path} is not a JMeter CSV result file (needs timeStamp, elapsed, label, success)")
            rows.append({"start": start, "end": start + elapsed / 1000.0, "elapsed_ms": elapsed,
                         "label": r.get("label", ""), "code": r.get("responseCode", ""),
                         "success": r.get("success", "").lower() == "true",
                         "message": r.get("failureMessage") or r.get("responseMessage") or ""})
    return rows


def created_at(job: Dict[str, Any]) -> float:
    """When the server created the job: finish time minus time in the worker minus time in the queue."""
    return job["ts"] - (job.get("run_ms") or 0) / 1000.0 - (job.get("queue_wait_ms") or 0) / 1000.0


# ---- statistics ----

def percentile(values: List[float], p: float) -> Optional[float]:
    """Nearest-rank percentile."""
    if not values:
        return None
    s = sorted(values)
    return s[max(0, math.ceil(p / 100.0 * len(s)) - 1)]


def dist(values: List[float]) -> Dict[str, Optional[float]]:
    return {"n": len(values), "avg": round(sum(values) / len(values), 1) if values else None,
            "p50": percentile(values, 50), "p95": percentile(values, 95), "p99": percentile(values, 99),
            "max": max(values) if values else None}


def agent_summary(jobs: List[Dict[str, Any]], seconds: float) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    by_kind: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for j in jobs:
        by_kind[j.get("kind") or "unknown"].append(j)
    for kind, rows in sorted(by_kind.items()):
        served = [j for j in rows if j.get("outcome") in SERVED]
        done = [j for j in served if j["outcome"] == "done"]
        degraded = [j for j in done if j.get("degraded")]
        cost = sum(j.get("cost_usd") or 0.0 for j in served)
        out[kind] = {
            "outcomes": dict(Counter(j.get("outcome") for j in rows)),
            "jobs": len(served),
            "done": len(done),
            "failed": len(served) - len(done),
            "degraded": len(degraded),
            "degraded_share": round(len(degraded) / len(done), 4) if done else None,
            "reasons": dict(Counter(j.get("reason") for j in served if j.get("reason"))),
            "throughput_per_s": round(len(done) / seconds, 2) if seconds > 0 else None,
            "agent_latency_ms": dist([(j.get("queue_wait_ms") or 0) + (j.get("run_ms") or 0) for j in served]),
            "queue_wait_ms": dist([j["queue_wait_ms"] for j in served if j.get("queue_wait_ms") is not None]),
            "run_ms": dist([j.get("run_ms") or 0 for j in served]),
            "llm_calls": sum(j.get("llm_calls") or 0 for j in served),
            "retries": sum(j.get("retries") or 0 for j in served),
            "tokens_in": sum(j.get("tokens_in") or 0 for j in served),
            "tokens_out": sum(j.get("tokens_out") or 0 for j in served),
            "cost_usd": round(cost, 6),
            "cost_per_1k_usd": round(cost / len(served) * 1000, 4) if served else None,
        }
    return out


def jmeter_summary(rows: List[Dict[str, Any]], seconds: float) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    by_label: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by_label[r["label"]].append(r)
    for label, rs in sorted(by_label.items()):
        errors = [r for r in rs if not r["success"]]
        out[label] = {
            "requests": len(rs),
            "errors": len(errors),
            "error_rate": round(len(errors) / len(rs), 4),
            "codes": dict(Counter(r["code"] for r in rs)),
            "throughput_per_s": round(len(rs) / seconds, 2) if seconds > 0 else None,
            "latency_ms": dist([float(r["elapsed_ms"]) for r in rs]),
        }
    return out


def samples_summary(samples: List[Dict[str, Any]]) -> Dict[str, Any]:
    depths = [s["queue_depth"] for s in samples if s.get("queue_depth") is not None]
    states = Counter(s.get("breaker") for s in samples if s.get("breaker"))
    total = sum(states.values())
    return {"samples": len(samples), "workers": len({s.get("worker") for s in samples}),
            "queue_depth": dist([float(d) for d in depths]),
            "breaker_time_share": {k: round(v / total, 4) for k, v in sorted(states.items())} if total else {}}


# ---- over time ----

def timeseries(jobs, samples, jtl, start: float, end: float, bucket_s: float) -> List[Dict[str, Any]]:
    n = max(1, math.ceil((end - start) / bucket_s))
    buckets = [{"t_s": round(i * bucket_s, 1), "jobs_done": 0, "jobs_degraded": 0, "jobs_failed": 0,
                "queue_depth": None, "in_flight": None, "workers_open": None, "breaker": None,
                "jmeter_requests": 0, "jmeter_errors": 0, "jmeter_p50_ms": None, "jmeter_p95_ms": None}
               for i in range(n)]

    def at(ts: float) -> Optional[Dict[str, Any]]:
        i = int((ts - start) // bucket_s)
        return buckets[i] if 0 <= i < n else None

    for j in jobs:
        b = at(j["ts"])
        if b is None or j.get("outcome") not in SERVED:
            continue
        if j["outcome"] == "failed":
            b["jobs_failed"] += 1
        else:
            b["jobs_done"] += 1
            b["jobs_degraded"] += 1 if j.get("degraded") else 0

    per_bucket: Dict[int, Dict[str, Dict[str, Any]]] = defaultdict(dict)    # bucket -> worker -> last sample
    for s in sorted(samples, key=lambda s: s["ts"]):
        i = int((s["ts"] - start) // bucket_s)
        if 0 <= i < n:
            per_bucket[i][s.get("worker")] = s
    for i, by_worker in per_bucket.items():
        last = list(by_worker.values())
        depths = [s["queue_depth"] for s in last if s.get("queue_depth") is not None]
        levels = [BREAKER_LEVEL.get(s.get("breaker"), 0) for s in last]
        buckets[i]["queue_depth"] = max(depths) if depths else None       # one queue: every worker sees it
        buckets[i]["in_flight"] = sum(s.get("in_flight") or 0 for s in last)
        buckets[i]["workers_open"] = sum(1 for s in last if s.get("breaker") == "open")
        buckets[i]["breaker"] = max(levels) if levels else None           # the worst worker

    elapsed: Dict[int, List[float]] = defaultdict(list)
    for r in jtl:
        b = at(r["start"])
        if b is None:
            continue
        b["jmeter_requests"] += 1
        b["jmeter_errors"] += 0 if r["success"] else 1
        elapsed[int((r["start"] - start) // bucket_s)].append(float(r["elapsed_ms"]))
    for i, vs in elapsed.items():
        buckets[i]["jmeter_p50_ms"] = percentile(vs, 50)
        buckets[i]["jmeter_p95_ms"] = percentile(vs, 95)
    return buckets


# ---- output ----

def fmt(v: Any) -> str:
    if v is None:
        return "-"
    if isinstance(v, float):
        return f"{v:,.4f}".rstrip("0").rstrip(".") if abs(v) < 1 else f"{v:,.1f}"
    return f"{v:,}" if isinstance(v, int) else str(v)


def markdown(summary: Dict[str, Any], sample_recap: Optional[str]) -> str:
    w = summary["window"]
    lines = [f"# Run {summary['run']}", "",
             f"Window: {w['seconds']:.0f} s ({w['source']}); {summary['samples']['workers']} worker(s).", ""]
    if summary["jmeter"]:
        lines += ["## Client (JMeter)", "",
                  "| label | requests | error rate | p50 ms | p95 ms | p99 ms | req/s | codes |",
                  "|---|---|---|---|---|---|---|---|"]
        for label, s in summary["jmeter"].items():
            d = s["latency_ms"]
            lines.append(f"| {label} | {fmt(s['requests'])} | {s['error_rate']:.2%} | {fmt(d['p50'])} | "
                         f"{fmt(d['p95'])} | {fmt(d['p99'])} | {fmt(s['throughput_per_s'])} | "
                         f"{', '.join(f'{k}: {v}' for k, v in sorted(s['codes'].items()))} |")
        lines.append("")
    lines += ["## Agent", "",
              "| kind | jobs | done | failed | degraded | p50 ms | p95 ms | p99 ms | queue wait p95 ms | done/s | "
              "model calls | retries | cost per 1K |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for kind, s in summary["agent"].items():
        d = s["agent_latency_ms"]
        share = f" ({s['degraded_share']:.1%})" if s["degraded_share"] is not None else ""
        lines.append(f"| {kind} | {fmt(s['jobs'])} | {fmt(s['done'])} | {fmt(s['failed'])} | "
                     f"{fmt(s['degraded'])}{share} | {fmt(d['p50'])} | {fmt(d['p95'])} | {fmt(d['p99'])} | "
                     f"{fmt(s['queue_wait_ms']['p95'])} | {fmt(s['throughput_per_s'])} | {fmt(s['llm_calls'])} | "
                     f"{fmt(s['retries'])} | ${s['cost_per_1k_usd'] if s['cost_per_1k_usd'] is not None else '-'} |")
    lines.append("")
    for kind, s in summary["agent"].items():
        if s["reasons"]:
            lines.append(f"- {kind} degraded/failed reasons: "
                         + ", ".join(f"{k} {v}" for k, v in sorted(s["reasons"].items(), key=lambda kv: -kv[1])))
    smp = summary["samples"]
    lines += ["", "## Queue and breaker", "",
              f"- Queue depth: avg {fmt(smp['queue_depth']['avg'])}, p95 {fmt(smp['queue_depth']['p95'])}, "
              f"max {fmt(smp['queue_depth']['max'])}",
              "- Breaker time share: " + (", ".join(f"{k} {v:.1%}" for k, v in smp["breaker_time_share"].items())
                                          or "no samples")]
    if summary.get("post"):
        p = summary["post"]
        lines += ["", "## Sample recap (post_recap)", "", f"- {p['label']}: code {p['code']}, {p['elapsed_ms']} ms"]
    if sample_recap:
        lines += ["", "```", sample_recap.strip(), "```"]
    return "\n".join(lines) + "\n"


def graphs(series: List[Dict[str, Any]], out_dir: str) -> List[str]:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed: no graphs (pip install matplotlib)", file=sys.stderr)
        return []
    t = [b["t_s"] for b in series]
    made = []

    def save(fig, name):
        path = os.path.join(out_dir, name)
        fig.tight_layout()
        fig.savefig(path, dpi=130)
        plt.close(fig)
        made.append(path)

    def plot(title, ylabel, lines, step=False):
        fig, ax = plt.subplots(figsize=(9, 3.2))
        for label, key in lines:
            ys = [b[key] for b in series]
            if all(y is None for y in ys):
                continue
            (ax.step if step else ax.plot)(t, [math.nan if y is None else y for y in ys], label=label,
                                           **({"where": "post"} if step else {}))
        ax.set_title(title)
        ax.set_xlabel("seconds since start")
        ax.set_ylabel(ylabel)
        ax.grid(alpha=0.3)
        if len(ax.get_lines()) > 1:
            ax.legend()
        return fig, ax

    fig, _ = plot("Queue depth (messages waiting)", "messages", [("queue depth", "queue_depth")])
    save(fig, "queue_depth.png")
    if any(b["jmeter_p50_ms"] is not None for b in series):
        fig, _ = plot("Client latency (JMeter)", "ms", [("p50", "jmeter_p50_ms"), ("p95", "jmeter_p95_ms")])
        save(fig, "latency.png")
    fig, ax = plot("Circuit breaker (worst worker)", "", [("state", "breaker")], step=True)
    ax.set_yticks([0, 1, 2])
    ax.set_yticklabels(["closed", "half open", "open"])
    save(fig, "breaker.png")
    for b in series:
        b["full"] = b["jobs_done"] - b["jobs_degraded"]
    fig, _ = plot("Agent jobs finished per bucket", "jobs",
                  [("done (full)", "full"), ("done (degraded)", "jobs_degraded"), ("failed", "jobs_failed")])
    save(fig, "jobs.png")
    return made


# ---- main ----

def analyze(run_dir: str, bucket_s: float = 5.0, since: Optional[float] = None, until: Optional[float] = None,
            post_check: bool = True) -> Tuple[Dict[str, Any], List[Dict[str, Any]], Optional[str]]:
    jtl_path = os.path.join(run_dir, "results.jtl")
    jtl_all = read_jtl(jtl_path) if os.path.exists(jtl_path) else []
    load = [r for r in jtl_all if not r["label"].startswith("post_")]
    post = [r for r in jtl_all if r["label"].startswith("post_")]
    jobs_all = read_jsonl(os.path.join(run_dir, "jobs-*.jsonl"))
    samples_all = read_jsonl(os.path.join(run_dir, "samples-*.jsonl"))
    if not jobs_all and not load:
        raise RunError(f"{run_dir}: no results.jtl and no jobs-*.jsonl")

    post_row = None
    if jtl_all and post_check:
        ok = [r for r in post if r["label"] == "post_recap" and r["success"]]
        if not ok:
            raise RunError("no successful post_recap row in results.jtl (the sample recap after the load); "
                           "use --no-post-check to analyze anyway")
        post_row = ok[-1]

    if since is not None or until is not None:
        start = since if since is not None else min(j["ts"] for j in jobs_all)
        end = until if until is not None else max(j["ts"] for j in jobs_all)
        source = "--since/--until"
    elif load:
        start, end, source = min(r["start"] for r in load), max(r["end"] for r in load), "JMeter load rows"
    else:
        start, end = min(created_at(j) for j in jobs_all), max(j["ts"] for j in jobs_all)
        source = "all job lines"
    seconds = max(end - start, 1e-9)

    jobs = [j for j in jobs_all if start <= created_at(j) < end]
    samples = [s for s in samples_all if start <= s["ts"] <= end]
    load = [r for r in load if start <= r["start"] < end]

    summary = {
        "run": os.path.basename(os.path.normpath(run_dir)),
        "window": {"start": start, "end": end, "seconds": round(seconds, 1), "source": source},
        "jmeter": jmeter_summary(load, seconds),
        "agent": agent_summary(jobs, seconds),
        "samples": samples_summary(samples),
        "post": ({"label": post_row["label"], "code": post_row["code"], "elapsed_ms": post_row["elapsed_ms"]}
                 if post_row else None),
    }
    series = timeseries(jobs, samples, load, start, end, bucket_s)
    recap_files = sorted(glob.glob(os.path.join(run_dir, "sample_recap*")))
    sample_recap = open(recap_files[-1], encoding="utf-8").read() if recap_files else None
    return summary, series, sample_recap


def write_report(run_dir: str, summary, series, sample_recap) -> str:
    out = os.path.join(run_dir, "report")
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    with open(os.path.join(out, "timeseries.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(series[0].keys()))
        w.writeheader()
        w.writerows(series)
    md = markdown(summary, sample_recap)
    with open(os.path.join(out, "summary.md"), "w", encoding="utf-8") as f:
        f.write(md)
    graphs(series, out)
    return md


def main(argv: Optional[Iterable[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Numbers and graphs of one load-test run.")
    ap.add_argument("run_dir")
    ap.add_argument("--bucket-s", type=float, default=5.0, help="time-series bucket, seconds (default 5)")
    ap.add_argument("--since", type=float, help="window start, epoch seconds")
    ap.add_argument("--until", type=float, help="window end, epoch seconds")
    ap.add_argument("--no-post-check", action="store_true", help="do not require the post_recap row")
    a = ap.parse_args(list(argv) if argv is not None else None)
    try:
        summary, series, sample_recap = analyze(a.run_dir, a.bucket_s, a.since, a.until, not a.no_post_check)
    except RunError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(write_report(a.run_dir, summary, series, sample_recap))
    print(f"report: {os.path.join(a.run_dir, 'report')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
