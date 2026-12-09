#!/usr/bin/env python3
"""Summarize one load-test directory (Part 4).  usage: python3 summarize_load.py <dir> [--drift]
Reads: client.txt (or endurance.csv), db.csv, consumer.csv, rabbit.csv, health_end.json, times.json
Writes: summary.md and summary.json"""
import csv, json, os, re, statistics, sys

d = sys.argv[1]
drift = "--drift" in sys.argv
times = json.load(open(f"{d}/times.json"))
t0, t1 = times["start"], times["end"]          # laptop clock: first request sent, client finished


def rows(name):
    p = f"{d}/{name}"
    if not os.path.exists(p):
        return []
    out = []
    for r in csv.DictReader(open(p)):
        try:
            out.append({k: (float(v) if v != "" else None) for k, v in r.items()})
        except ValueError:
            pass
    return out


def window(rs, a, b):
    return [r for r in rs if a <= r["t"] <= b]


def col(rs, name):
    return [r[name] for r in rs if r.get(name) is not None]


def avg(v): return round(sum(v) / len(v), 1) if v else None
def mx(v): return round(max(v), 1) if v else None


db, con, rab = rows("db.csv"), rows("consumer.csv"), rows("rabbit.csv")
# the run window plus 60 s after the client ends, so the consumer's catch-up is included
run = lambda rs: window(rs, t0, t1 + 60)
S = {}

# ---- client
if os.path.exists(f"{d}/client.txt"):
    txt = open(f"{d}/client.txt").read()
    g = lambda pat: (re.search(pat, txt, re.M).group(1) if re.search(pat, txt, re.M) else None)
    S["swipes_ok"] = g(r"Successful swipes: (\d+)")
    S["swipes_failed"] = g(r"Failed swipes: (\d+)")
    S["throughput"] = g(r"^Throughput: ([\d.]+)")
    m = re.search(r"mean=([\d.]+) median=([\d.]+) p95=([\d.]+) p99=([\d.]+) min=([\d.]+) max=([\d.]+)", txt)
    if m:
        S["ingest_p50"], S["ingest_p95"], S["ingest_p99"], S["ingest_max"] = m.group(2), m.group(3), m.group(4), m.group(6)

# ---- database node
w = run(db)
S["db_cpu_avg"], S["db_cpu_max"] = avg(col(w, "cpu_pct")), mx(col(w, "cpu_pct"))
S["db_steal_max"] = mx(col(w, "steal_pct"))
S["db_iowait_max"] = mx(col(w, "iowait_pct"))
S["db_mem_max_mb"] = mx(col(w, "mem_used_mb"))
S["db_tps_avg"], S["db_tps_max"] = avg(col(w, "pg_tps")), mx(col(w, "pg_tps"))
S["db_rows_written_ps_avg"] = avg(col(w, "pg_rows_written_ps"))
S["db_connections_max"] = mx(col(w, "pg_connections"))
S["db_active_max"] = mx(col(w, "pg_active"))
S["db_lock_waiters_max"] = mx(col(w, "pg_lock_waiters"))
S["db_samples_with_lock_wait"] = sum(1 for v in col(w, "pg_lock_waiters") if v > 0)
hr = col(w, "pg_hit_ratio")
S["db_hit_ratio_avg"], S["db_hit_ratio_min"] = (round(sum(hr) / len(hr), 4), round(min(hr), 4)) if hr else (None, None)
S["db_disk_read_mbps_avg"], S["db_disk_read_mbps_max"] = avg(col(w, "disk_read_mbps")), mx(col(w, "disk_read_mbps"))
S["db_disk_write_mbps_avg"], S["db_disk_write_mbps_max"] = avg(col(w, "disk_write_mbps")), mx(col(w, "disk_write_mbps"))
dd = col(w, "pg_deadlocks")
S["db_deadlocks"] = round(dd[-1] - dd[0]) if dd else None
sz = col(w, "pg_db_size_mb")
S["db_size_growth_mb"] = round(sz[-1] - sz[0]) if sz else None
fr = col(w, "disk_free_gb")
S["db_disk_free_min_gb"] = round(min(fr), 1) if fr else None

# ---- consumer node
w = run(con)
q = col(w, "queue_depth")
S["queue_max"], S["queue_avg"] = mx(q), avg(q)
S["consumer_processed_ps_max"] = mx(col(w, "processed_ps"))
S["consumer_rss_max_mb"] = mx(col(w, "consumer_rss_mb"))
S["consumer_cpu_max"] = mx(col(w, "cpu_pct"))
S["lag_p95_max_ms"] = mx(col(w, "lag_p95_ms"))
S["db_buffered_max"] = mx(col(w, "db_buffered"))
drained = [r["t"] for r in con if r["t"] > t1 and r.get("queue_depth") is not None and r["queue_depth"] == 0]
S["seconds_to_drain_after_client"] = round(drained[0] - t1) if drained else None
if len(q) > 8:   # trend of the queue depth in the middle half of the run (messages per second)
    mid = [r for r in window(con, t0, t1) if r.get("queue_depth") is not None]
    mid = mid[len(mid) // 4: 3 * len(mid) // 4]
    if len(mid) > 3:
        xs, ys = [r["t"] for r in mid], [r["queue_depth"] for r in mid]
        mean_x, mean_y = sum(xs) / len(xs), sum(ys) / len(ys)
        den = sum((x - mean_x) ** 2 for x in xs)
        S["queue_trend_per_s"] = round(sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys)) / den, 1) if den else 0

# ---- broker node
w = run(rab)
S["rabbit_container_mem_max_mb"] = mx(col(w, "container_mem_mb"))
S["rabbit_container_cpu_max"] = mx(col(w, "container_cpu_pct"))
S["rabbit_node_cpu_max"] = mx(col(w, "cpu_pct"))
S["rabbit_steal_max"] = mx(col(w, "steal_pct"))

# ---- consumer counters at the end
if os.path.exists(f"{d}/health_end.json"):
    h = json.load(open(f"{d}/health_end.json"))
    ft, st = h.get("dbFlushTime", {}), h.get("dbStaleness", {})
    S["flush_time_p50_p95_max_ms"] = f'{ft.get("p50Ms")}/{ft.get("p95Ms")}/{ft.get("maxMs")}'
    S["staleness_p50_p95_max_ms"] = f'{st.get("p50Ms")}/{st.get("p95Ms")}/{st.get("maxMs")}'
    S["flushed_processed"] = f'{h.get("dbFlushedEvents")}/{h.get("swipesProcessed")}'
    S["flush_failures"] = h.get("dbFlushFailures")
    S["breaker_opens"] = h.get("dbBreakerOpens")
    S["dlq_events"] = h.get("dlqEvents")
    S["dropped_after_retries"] = h.get("droppedAfterRetries")
    S["peak_queue_consumer"] = h.get("peakQueueDepth")

# ---- drift (endurance): first 5 minutes vs last 5 minutes
drift_rows = []
if drift:
    a, b = t0 + 60, t0 + 360            # skip the first minute (warmup)
    c, e = t1 - 300, t1
    def cmp(label, rs, name, fn=avg):
        x, y = fn(col(window(rs, a, b), name)), fn(col(window(rs, c, e), name))
        drift_rows.append((label, x, y))
    cmp("DB CPU % (avg)", db, "cpu_pct")
    cmp("DB memory used MB (max)", db, "mem_used_mb", mx)
    cmp("DB transactions/s (avg)", db, "pg_tps")
    cmp("DB buffer cache hit ratio (avg)", db, "pg_hit_ratio")
    cmp("DB connections (max)", db, "pg_connections", mx)
    cmp("DB size MB (end of window)", db, "pg_db_size_mb", mx)
    cmp("DB disk free GB (min)", db, "disk_free_gb", lambda v: round(min(v), 2) if v else None)
    cmp("queue depth (avg)", con, "queue_depth")
    cmp("consumer RSS MB (max)", con, "consumer_rss_mb", mx)
    cmp("consumer threads (max)", con, "consumer_threads", mx)
    cmp("consumer lag p95 ms (max)", con, "lag_p95_ms", mx)
    cmp("consumer processed/s (avg)", con, "processed_ps")
    cmp("RabbitMQ container memory MB (max)", rab, "container_mem_mb", mx)
    cmp("RabbitMQ container CPU % (avg)", rab, "container_cpu_pct")
    cmp("RabbitMQ node disk free GB (min)", rab, "disk_free_gb", lambda v: round(min(v), 2) if v else None)
    ec = rows("endurance.csv")
    if ec:
        for label, name, fn in (("ingest swipes/s (avg)", "swipes_per_s", avg), ("ingest p95 ms (avg)", "p95_ms", avg),
                                ("ingest p99 ms (avg)", "p99_ms", avg), ("failed swipes (sum per 10 s, avg)", "failed", avg)):
            x = fn(col(window(ec, a, b), name))
            y = fn(col(window(ec, c, e), name))
            drift_rows.append((label, x, y))

json.dump({"summary": S, "drift": drift_rows}, open(f"{d}/summary.json", "w"), indent=1)
lines = ["| metric | value |", "|---|---|"] + [f"| {k} | {v} |" for k, v in S.items()]
if drift_rows:
    lines += ["", "| drift: metric | first 5 min | last 5 min |", "|---|---|---|"] + [f"| {a} | {b} | {c} |" for a, b, c in drift_rows]
open(f"{d}/summary.md", "w").write("\n".join(lines) + "\n")
print("\n".join(lines))
