#!/usr/bin/env python3
"""Charts for the performance report. Reads the saved result folders and writes PNG files.

usage:  python3 make_charts.py            (from anywhere; paths are relative to this file)
reads:  ../load-tests/results/<run folders>   (db.csv, consumer.csv, rabbit.csv, endurance.csv, times.json, summary.md)
writes: ../load-tests/charts/*.png

Style rules (from the data-viz method): one y-axis per panel (two measures = two panels, never a dual axis), categorical
colors in fixed order (blue, orange, aqua; validated for color-vision deficiency), thin 2 px lines, recessive grid,
text in neutral ink, series identified by a legend AND a direct label at the line end.
"""
import csv
import glob
import json
import os
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "load-tests", "results")
OUT = os.path.join(HERE, "..", "load-tests", "charts")
os.makedirs(OUT, exist_ok=True)

# fixed categorical order (validated: lightness band, chroma, color-vision separation); text and surface tokens
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
INK, INK2, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "text.color": INK, "axes.labelcolor": INK2,
    "xtick.color": INK2, "ytick.color": INK2, "axes.edgecolor": GRID, "axes.facecolor": SURFACE,
    "figure.facecolor": SURFACE, "savefig.facecolor": SURFACE, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.6, "axes.axisbelow": True, "axes.spines.top": False, "axes.spines.right": False,
    "lines.linewidth": 2.0, "legend.frameon": False,
})

# exact folders used in the report
RUNS = {
    "baseline": "baseline_final_20261117_193827",   # final database node (t3.large)
    "stress": "stress_final_20261117_194159",
    "baseline_small": "baseline_20261117_114150",    # first runs, database t3.small (kept as comparison)
    "stress_small": "stress_20261117_114817",
    "endurance": "endurance_wal12_20261117_184948",   # final 30-minute run (max_wal_size 12 GB)
    "endurance4": "endurance_20261117_145336",        # earlier 30-minute run (max_wal_size 4 GB)
    "failed": "endurance_20261117_121329",
    "check1": "check_20261117_130623",
    "check3": "check3_20261117_140337",
    "check4": "check4_20261117_183125",
}


def folder(key):
    return os.path.join(RES, RUNS[key])


def rows(key, name):
    path = os.path.join(folder(key), name)
    out = []
    for r in csv.DictReader(open(path)):
        try:
            out.append({k: (float(v) if v != "" else None) for k, v in r.items()})
        except ValueError:
            pass
    return out


def start(key):
    return json.load(open(os.path.join(folder(key), "times.json")))["start"]


def series(rs, t0, col, scale=1.0):
    """(x, y) lists. If the samples have a gap (the node did not answer), a NaN is inserted so no line is drawn across it."""
    pts = [((r["t"] - t0), r[col] * scale) for r in rs if r.get(col) is not None]
    xs, ys = [], []
    steps = sorted(b[0] - a[0] for a, b in zip(pts, pts[1:]))
    typical = steps[len(steps) // 2] if steps else 1
    for i, (x, y) in enumerate(pts):
        if i and x - pts[i - 1][0] > 4 * typical:
            xs.append((x + pts[i - 1][0]) / 2)
            ys.append(float("nan"))
        xs.append(x)
        ys.append(y)
    return xs, ys


def thousands(x, _):
    return f"{x:,.0f}"


def style(ax, ylabel, xlabel=None):
    ax.set_ylabel(ylabel)
    if xlabel:
        ax.set_xlabel(xlabel)
    ax.yaxis.set_major_formatter(FuncFormatter(thousands))


def end_label(ax, xs, ys, text, color, dy=0):
    if xs:
        ax.annotate(text, (xs[-1], ys[-1]), xytext=(4, dy), textcoords="offset points", color=color,
                    fontsize=8, va="center")


def save(fig, name, title):
    fig.suptitle(title, x=0.01, ha="left", fontsize=10, fontweight="bold", color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(os.path.join(OUT, name), dpi=170)
    plt.close(fig)
    print("wrote", name)


def checkpoint_marks(key):
    """(minute, kind) for every step of the checkpoint counters in db.csv; kind is 'forced' or 'timed'."""
    t0, marks, prev = start(key), [], None
    for r in rows(key, "db.csv"):
        if r.get("pg_checkpoints_req") is None:
            continue
        cur = (r["pg_checkpoints_req"], r["pg_checkpoints_timed"])
        if prev and cur != prev:
            marks.append(((r["t"] - t0) / 60, "forced" if cur[0] != prev[0] else "timed"))
        prev = cur
    return marks


# ---------------------------------------------------------------- 1. queue depth: baseline vs stress
def fig_queue_baseline_stress():
    fig, ax = plt.subplots(figsize=(7.2, 3.2))
    for key, color, label in (("baseline", BLUE, "baseline, 500K swipes"), ("stress", ORANGE, "stress, 1M swipes")):
        t0 = start(key)
        xs, ys = series(rows(key, "consumer.csv"), t0, "queue_depth")
        ax.plot(xs, ys, color=color, label=label)
        i = max((k for k in range(len(ys)) if ys[k] == ys[k]), key=lambda k: ys[k])
        off = (-78, 14) if key == "baseline" else (6, 2)
        ax.annotate(f"peak {ys[i]:,.0f}", (xs[i], ys[i]), xytext=off, textcoords="offset points", color=color, fontsize=8)
    style(ax, "messages waiting in RabbitMQ", "seconds since the client started (includes the 32 s warm-up)")
    ax.legend(loc="upper left")
    save(fig, "fig1_queue_depth_baseline_vs_stress.png", "Queue depth at 11 to 12k swipes/s: it grows while the load lasts")


# ---------------------------------------------------------------- 2. endurance: queue depth and lag (two panels)
def fig_endurance_queue():
    t0 = start("endurance")
    rs = rows("endurance", "consumer.csv")
    fig, axes = plt.subplots(2, 1, figsize=(7.2, 4.6), sharex=True)
    xs, ys = series(rs, t0, "queue_depth")
    axes[0].plot([x / 60 for x in xs], ys, color=BLUE)
    style(axes[0], "queue depth (messages)")
    axes[0].set_title("messages waiting in RabbitMQ (dashed lines: database checkpoints)", loc="left", fontsize=9, color=INK2)
    for minute, kind in checkpoint_marks("endurance"):
        for ax in axes:
            ax.axvline(minute, color=INK2, linewidth=1, linestyle=(0, (4, 3)))
        axes[0].annotate(kind, (minute, 105000), xytext=(3, 0), textcoords="offset points", color=INK2, fontsize=8)
    xs, ys = series(rs, t0, "lag_p95_ms", 0.001)
    axes[1].plot([x / 60 for x in xs], ys, color=ORANGE)
    axes[1].axhline(60, color=INK2, linewidth=1, linestyle=(0, (4, 3)))
    axes[1].annotate("queue message TTL: 60 s (older messages are dropped)", (0.3, 60), xytext=(0, 4),
                     textcoords="offset points", color=INK2, fontsize=8)
    style(axes[1], "seconds", "minutes since the client started")
    axes[1].set_title("consumer lag, p95 so far (cumulative since the start of the run; event created -> applied)", loc="left", fontsize=9, color=INK2)
    axes[1].set_ylim(0, 70)
    axes[1].set_xlim(0, 31)
    save(fig, "fig2_endurance_queue_and_lag.png", "Endurance, 30 min at 7,500 swipes/s: three checkpoints, three queue bursts, nothing lost")


# ---------------------------------------------------------------- 2b. before / after: the two 30-minute runs
def fig_endurance_compare():
    fig, ax = plt.subplots(figsize=(7.2, 3.4))
    for key, color, label in (("endurance4", ORANGE, "max_wal_size 4 GB"), ("endurance", BLUE, "max_wal_size 12 GB")):
        xs, ys = series(rows(key, "consumer.csv"), start(key), "queue_depth")
        ax.plot([x / 60 for x in xs], ys, color=color, label=label)
    for minute, kind in checkpoint_marks("endurance"):
        ax.axvline(minute, color=BLUE, linewidth=1, linestyle=(0, (4, 3)), alpha=0.6)
    style(ax, "messages waiting in RabbitMQ", "minutes since the client started")
    ax.set_xlim(0, 31)
    ax.legend(loc="upper left")
    save(fig, "fig12_endurance_4gb_vs_12gb_wal.png",
         "30 min at 7,500/s: 9 queue bursts with a 4 GB WAL limit, 3 with 12 GB")


# ---------------------------------------------------------------- 3. endurance: database panels
def fig_endurance_db():
    t0 = start("endurance")
    rs = rows("endurance", "db.csv")
    panels = (("pg_tps", "transactions / s", BLUE, 1), ("cpu_pct", "CPU %", ORANGE, 1),
              ("iowait_pct", "I/O wait %", AQUA, 1), ("pg_hit_ratio", "buffer cache hit ratio, %", BLUE, 100))
    fig, axes = plt.subplots(4, 1, figsize=(7.2, 6.2), sharex=True)
    for ax, (col, label, color, scale) in zip(axes, panels):
        xs, ys = series(rs, t0, col, scale)
        ax.plot([x / 60 for x in xs], ys, color=color)
        style(ax, label)
        ax.set_title(label, loc="left", fontsize=9, color=INK2)
        ax.set_ylabel("")
    axes[1].set_ylim(0, 105)
    axes[2].set_ylim(0, 20)
    axes[3].set_ylim(98, 100.2)
    axes[3].set_xlabel("minutes since the client started")
    axes[3].set_xlim(0, 31)
    save(fig, "fig3_endurance_database.png", "Final 30-minute run, database node (t3.large, 2 GB shared buffers, 12 GB WAL limit)")


# ---------------------------------------------------------------- 4. memory patterns (one unit: MB)
def fig_memory():
    t0 = start("endurance")
    fig, ax = plt.subplots(figsize=(7.2, 3.4))
    for fname, col, color, label in (("db.csv", "mem_used_mb", BLUE, "database node, memory used"),
                                     ("consumer.csv", "consumer_rss_mb", ORANGE, "consumer process (RSS)"),
                                     ("rabbit.csv", "container_mem_mb", AQUA, "RabbitMQ container")):
        xs, ys = series(rows("endurance", fname), t0, col)
        xs = [x / 60 for x in xs]
        ax.plot(xs, ys, color=color, label=label)
        end_label(ax, xs, ys, f"{ys[-1]:,.0f} MB", color)
    style(ax, "MB", "minutes since the client started")
    ax.set_xlim(0, 33)
    ax.legend(loc="upper left")
    save(fig, "fig4_endurance_memory.png", "Memory over 30 minutes: consumer flat, broker follows the queue, DB fills cache")


# ---------------------------------------------------------------- 5. the memory fix: small DB node vs large DB node
def fig_memory_fix():
    fig, axes = plt.subplots(2, 1, figsize=(7.2, 4.8), sharex=True)
    for key, color, label in (("check1", ORANGE, "database t3.small (512 MB shared buffers)"),
                              ("check3", BLUE, "database t3.large (2 GB shared buffers)")):
        t0 = start(key)
        rs = rows(key, "consumer.csv")
        xs, ys = series(rs, t0, "processed_ps")
        axes[0].plot([x / 60 for x in xs], ys, color=color, label=label)
        xs, ys = series(rs, t0, "queue_depth")
        axes[1].plot([x / 60 for x in xs], ys, color=color)
    axes[0].axhline(7500, color=INK2, linewidth=1, linestyle=(0, (4, 3)))
    axes[0].annotate("ingest rate 7,500/s", (9.2, 7500), xytext=(0, 5), textcoords="offset points", color=INK2, fontsize=8)
    style(axes[0], "swipes processed / s")
    axes[0].set_title("consumer processing rate", loc="left", fontsize=9, color=INK2)
    axes[0].legend(loc="lower left")
    axes[0].set_ylim(0, 13000)
    style(axes[1], "queue depth", "minutes since the client started")
    axes[1].set_title("messages waiting in RabbitMQ", loc="left", fontsize=9, color=INK2)
    axes[1].set_xlim(0, 13)
    save(fig, "fig5_memory_fix_check1_vs_check3.png", "12 min at 7,500 swipes/s: the database needed memory, not tuning")


# ---------------------------------------------------------------- 6. the failed endurance run
def fig_failed():
    t0 = start("failed")
    rs_c, rs_d = rows("failed", "consumer.csv"), rows("failed", "db.csv")
    fig, axes = plt.subplots(3, 1, figsize=(7.2, 6.0), sharex=True)
    xs, ys = series(rs_c, t0, "db_buffered")
    axes[0].plot([x / 60 for x in xs], ys, color=BLUE)
    axes[0].set_title("swipes buffered in the consumer, waiting for the database", loc="left", fontsize=9, color=INK2)
    style(axes[0], "")
    xs, ys = series(rs_d, t0, "pg_tps")
    axes[1].plot([x / 60 for x in xs], ys, color=ORANGE, label="transactions / s")
    style(axes[1], "")
    axes[1].set_title("database transactions per second", loc="left", fontsize=9, color=INK2)
    xs, ys = series(rs_d, t0, "iowait_pct")
    axes[2].plot([x / 60 for x in xs], ys, color=AQUA)
    axes[2].set_title("database I/O wait, %", loc="left", fontsize=9, color=INK2)
    style(axes[2], "", "minutes since the client started")
    axes[2].set_xlim(0, 36)
    axes[0].annotate("gap: the consumer stopped answering (out of memory)", (11.3, 330000), color=INK2, fontsize=8)
    save(fig, "fig6_failed_endurance_first_attempt.png", "First endurance attempt: database slows, buffer grows, consumer dies")


# ---------------------------------------------------------------- 7. batch-size experiment (read from the saved table)
def table(path):
    lines = [l for l in open(path).read().strip().split("\n") if l.startswith("|") and not l.startswith("|---")]
    head = [c.strip() for c in lines[0].strip("|").split("|")]
    return [dict(zip(head, [c.strip() for c in l.strip("|").split("|")])) for l in lines[1:]]


def fig_batch():
    path = glob.glob(os.path.join(RES, "batch_*", "summary.md"))[0]
    rs = table(path)
    labels = [f'{r["batch"]}/{r["flush ms"]}' for r in rs]
    stal = [float(r["staleness p50/p95/max ms"].split("/")[1]) for r in rs]
    peak = [float(r["peak queue"]) for r in rs]
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.2))
    for ax, vals, title in ((axes[0], stal, "staleness p95 (ms)"), (axes[1], peak, "peak queue depth (messages)")):
        bars = ax.bar(labels, vals, color=BLUE, width=0.6)
        ax.set_yscale("log")
        ax.set_title(title, loc="left", fontsize=9, color=INK2)
        ax.set_xlabel("batch size / flush interval (ms)")
        for b, v in zip(bars, vals):
            ax.annotate(f"{v:,.0f}", (b.get_x() + b.get_width() / 2, v), xytext=(0, 2), textcoords="offset points",
                        ha="center", fontsize=8, color=INK2)
        ax.tick_params(axis="x", labelsize=7.5)
    axes[0].set_ylim(10, 60000)
    axes[1].set_ylim(5, 100000)
    save(fig, "fig7_batch_size_experiment.png", "Batch size and flush interval: staleness and queue depth rise sharply above 1,000")


# ---------------------------------------------------------------- 8. rate sweep
def fig_sweep():
    path = glob.glob(os.path.join(RES, "sweep_summary_*.md"))[0]
    rs = table(path)
    rates = [r["target swipes/s"] for r in rs]
    qmax = [float(r["queue max"]) for r in rs]
    lag = [float(r["lag p95 max ms"]) / 1000 for r in rs]
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.2))
    for ax, vals, title, fmt in ((axes[0], qmax, "peak queue depth (messages)", "{:,.0f}"),
                                 (axes[1], lag, "consumer lag p95, max (s)", "{:.1f}")):
        bars = ax.bar(rates, vals, color=BLUE, width=0.6)
        ax.set_title(title, loc="left", fontsize=9, color=INK2)
        ax.set_xlabel("target swipes/s (2-minute runs)")
        for b, v in zip(bars, vals):
            ax.annotate(fmt.format(v), (b.get_x() + b.get_width() / 2, v), xytext=(0, 2), textcoords="offset points",
                        ha="center", fontsize=8, color=INK2)
    axes[0].yaxis.set_major_formatter(FuncFormatter(thousands))
    save(fig, "fig8_rate_sweep.png", "Rate sweep: stable to 7,500/s, borderline at 9,000, unstable at 10,500")


# ---------------------------------------------------------------- 9. pool experiment (read from the saved table)
def fig_pool():
    path = glob.glob(os.path.join(RES, "pool_*", "summary.md"))[0]
    rs = table(path)
    sizes = [r["servlet pool size"] for r in rs]
    reads = [float(r["reads/s"]) for r in rs]
    stal = [float(r["staleness p50/p95 ms"].split("/")[1]) / 1000 for r in rs]
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.2))
    for ax, vals, title, fmt in ((axes[0], reads, "read throughput on the test node (reads/s)", "{:,.0f}"),
                                 (axes[1], stal, "consumer staleness p95 (s)", "{:.1f}")):
        bars = ax.bar(sizes, vals, color=BLUE, width=0.5)
        ax.set_title(title, loc="left", fontsize=9, color=INK2)
        ax.set_xlabel("servlet connection-pool size per node")
        for b, v in zip(bars, vals):
            ax.annotate(fmt.format(v), (b.get_x() + b.get_width() / 2, v), xytext=(0, 2), textcoords="offset points",
                        ha="center", fontsize=8, color=INK2)
    save(fig, "fig9_connection_pool_experiment.png", "Connection pool: more read capacity means a staler write path (one shared database)")


# ---------------------------------------------------------------- 10. connections over the endurance run
def fig_connections():
    t0 = start("endurance")
    rs = rows("endurance", "db.csv")
    fig, ax = plt.subplots(figsize=(7.2, 2.8))
    xs, ys = series(rs, t0, "pg_connections")
    ax.plot([x / 60 for x in xs], ys, color=BLUE, label="open connections")
    xs, ys = series(rs, t0, "pg_active")
    ax.plot([x / 60 for x in xs], ys, color=ORANGE, label="actively running a query")
    style(ax, "connections", "minutes since the client started")
    ax.set_ylim(0, 20)
    ax.set_xlim(0, 31)
    ax.legend(loc="center right")
    save(fig, "fig10_endurance_connections.png", "Database connections over 30 minutes: steady at 15, never exhausted")


# ---------------------------------------------------------------- 11. the cause of the bursts: checkpoints
def fig_checkpoint():
    fig, axes = plt.subplots(2, 1, figsize=(7.2, 4.8), sharex=True)
    for key, color, label in (("check3", ORANGE, "max_wal_size 4 GB"), ("check4", BLUE, "max_wal_size 12 GB")):
        xs, ys = series(rows(key, "consumer.csv"), start(key), "queue_depth")
        axes[0].plot([x / 60 for x in xs], ys, color=color, label=label)
    style(axes[0], "queue depth")
    axes[0].set_title("messages waiting in RabbitMQ (same test, 12 min at 7,500 swipes/s)", loc="left", fontsize=9, color=INK2)
    axes[0].legend(loc="upper left")
    t0 = start("check4")
    rs = rows("check4", "db.csv")
    xs, ys = series(rs, t0, "pg_tps")
    axes[1].plot([x / 60 for x in xs], ys, color=BLUE)
    prev = None
    for r in rs:
        if r.get("pg_checkpoints_req") is None:
            continue
        cur = (r["pg_checkpoints_req"], r["pg_checkpoints_timed"])
        if prev and cur != prev:
            kind = "forced" if cur[0] != prev[0] else "timed (15 min timer)"
            for ax in axes:
                ax.axvline((r["t"] - t0) / 60, color=INK2, linewidth=1, linestyle=(0, (4, 3)))
            axes[1].annotate(f"checkpoint, {kind}", ((r["t"] - t0) / 60, 12), xytext=(6, 0), textcoords="offset points",
                             color=INK2, fontsize=8)
        prev = cur
    style(axes[1], "transactions / s", "minutes since the client started")
    axes[1].set_title("database transactions per second, 12 GB run (forced checkpoints: 0)", loc="left", fontsize=9, color=INK2)
    axes[1].set_xlim(0, 13)
    save(fig, "fig11_checkpoint_stalls.png", "The queue bursts are checkpoints: the stall begins at the checkpoint")


if __name__ == "__main__":
    fig_queue_baseline_stress()
    fig_endurance_queue()
    fig_endurance_compare()
    fig_endurance_db()
    fig_memory()
    fig_memory_fix()
    fig_failed()
    fig_batch()
    fig_sweep()
    fig_pool()
    fig_connections()
    fig_checkpoint()
