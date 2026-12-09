#!/usr/bin/env python3
"""Node-side sampler for the load tests (Part 4). Runs ON a node and appends one CSV row every --interval seconds.
Stops when it is killed (the orchestrator does that). Standard library only.

Always recorded: cpu / steal / iowait %, memory used (MB), disk free (GB), disk read / write (MB/s).
Optional:
  --pg NAME        also Postgres numbers from container NAME: connections, active queries, sessions waiting on locks,
                   transactions/s, buffer cache hit ratio, rows written/s, deadlocks, temp bytes, database size
  --consumer       also the consumer's /health on localhost:8081: queue depth, swipes processed/s, write buffer, process RSS
  --docker NAME    also CPU and memory of docker container NAME (the RabbitMQ broker)
"""
import argparse, json, os, re, subprocess, time, urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--interval", type=float, default=5)
ap.add_argument("--pg")
ap.add_argument("--consumer", action="store_true")
ap.add_argument("--docker")
a = ap.parse_args()


def cpu_times():
    return list(map(int, open("/proc/stat").readline().split()[1:9]))  # user nice system idle iowait irq softirq steal


def disk_bytes():
    r = w = 0
    for line in open("/proc/diskstats"):
        p = line.split()
        if re.fullmatch(r"nvme\d+n\d+|xvd[a-z]|sd[a-z]", p[2]):  # whole disks only, not partitions
            r += int(p[5]) * 512
            w += int(p[9]) * 512
    return r, w


def mem_used_mb():
    m = {}
    for line in open("/proc/meminfo"):
        k, v = line.split(":")
        m[k] = int(v.split()[0])
    return (m["MemTotal"] - m["MemAvailable"]) / 1024.0


PG_SQL = ("select d.numbackends, d.xact_commit + d.xact_rollback, d.blks_hit, d.blks_read, d.tup_inserted + d.tup_updated, "
          "d.deadlocks, d.temp_bytes, pg_database_size('ski'), "
          "(select count(*) filter (where state = 'active') from pg_stat_activity where datname = 'ski'), "
          "(select count(*) filter (where wait_event_type = 'Lock') from pg_stat_activity where datname = 'ski'), "
          "(select checkpoints_req from pg_stat_bgwriter), (select checkpoints_timed from pg_stat_bgwriter) "
          "from pg_stat_database d where d.datname = 'ski'")


def pg_row():
    out = subprocess.run(["docker", "exec", a.pg, "psql", "-U", "ski", "-d", "ski", "-At", "-F", ",", "-c", PG_SQL],
                         capture_output=True, text=True, timeout=15).stdout.strip()
    return [float(x) for x in out.split(",")]


def consumer_row():
    h = json.load(urllib.request.urlopen("http://localhost:8081/health", timeout=5))
    pid = subprocess.run(["systemctl", "show", "-p", "MainPID", "--value", "ski-consumer"],
                         capture_output=True, text=True).stdout.strip()
    rss = threads = 0
    try:
        for line in open("/proc/%s/status" % pid):
            if line.startswith("VmRSS"):
                rss = int(line.split()[1]) / 1024.0
            elif line.startswith("Threads"):
                threads = int(line.split()[1])
    except OSError:
        pass
    return h, rss, threads


def docker_row():
    out = subprocess.run(["docker", "stats", "--no-stream", "--format", "{{.CPUPerc}},{{.MemUsage}}", a.docker],
                         capture_output=True, text=True, timeout=20).stdout.strip()
    cpu, mem = out.split(",", 1)
    value, unit = re.match(r"([\d.]+)\s*([KMG]i?B)", mem.split("/")[0].strip()).groups()
    mb = float(value) * {"KiB": 1 / 1024, "MiB": 1, "GiB": 1024, "KB": 1 / 1024, "MB": 1, "GB": 1024}[unit]
    return float(cpu.strip("%")), mb


cols = ["t", "cpu_pct", "steal_pct", "iowait_pct", "mem_used_mb", "disk_free_gb", "disk_read_mbps", "disk_write_mbps"]
if a.pg:
    cols += ["pg_connections", "pg_active", "pg_lock_waiters", "pg_tps", "pg_hit_ratio", "pg_rows_written_ps",
             "pg_deadlocks", "pg_temp_mb", "pg_db_size_mb", "pg_checkpoints_req", "pg_checkpoints_timed"]
if a.consumer:
    cols += ["queue_depth", "processed_total", "processed_ps", "db_buffered", "aggregator_queued", "lag_p95_ms",
             "consumer_rss_mb", "consumer_threads"]
if a.docker:
    cols += ["container_cpu_pct", "container_mem_mb"]

f = open(a.out, "w", buffering=1)
f.write(",".join(cols) + "\n")
prev_cpu, prev_disk, prev_t = cpu_times(), disk_bytes(), time.time()
prev_pg = prev_processed = None
time.sleep(a.interval)
while True:
    now = time.time()
    c, d = cpu_times(), disk_bytes()
    dt = max(now - prev_t, 1e-6)
    delta = [x - y for x, y in zip(c, prev_cpu)]
    total = max(sum(delta), 1)
    st = os.statvfs("/")
    row = [round(now, 1), round(100 - 100 * (delta[3] + delta[4]) / total, 1), round(100 * delta[7] / total, 1),
           round(100 * delta[4] / total, 1), round(mem_used_mb(), 0), round(st.f_bavail * st.f_frsize / 1e9, 2),
           round((d[0] - prev_disk[0]) / dt / 1e6, 2), round((d[1] - prev_disk[1]) / dt / 1e6, 2)]
    if a.pg:
        try:
            p = pg_row()
            if prev_pg is None:
                prev_pg = p
            hits, reads = p[2] - prev_pg[2], p[3] - prev_pg[3]
            row += [p[0], p[8], p[9], round((p[1] - prev_pg[1]) / dt, 1),
                    round(hits / (hits + reads), 4) if hits + reads > 0 else 1,
                    round((p[4] - prev_pg[4]) / dt, 1), p[5], round(p[6] / 1e6, 1), round(p[7] / 1e6, 1),
                    p[10], p[11]]   # cumulative checkpoint counters: a step in pg_checkpoints_req marks a forced checkpoint
            prev_pg = p
        except Exception:
            row += [""] * 11
    if a.consumer:
        try:
            h, rss, threads = consumer_row()
            processed = h.get("swipesProcessed", 0)
            rate = 0 if prev_processed is None else max(0, (processed - prev_processed) / dt)
            prev_processed = processed
            row += [h.get("queuedMessages", ""), processed, round(rate), h.get("dbBufferedEvents", ""),
                    h.get("aggregatorQueued", ""), h.get("lag", {}).get("p95Ms", ""), round(rss, 0), threads]
        except Exception:
            row += [""] * 8
    if a.docker:
        try:
            row += list(docker_row())
        except Exception:
            row += ["", ""]
    f.write(",".join(str(x) for x in row) + "\n")
    prev_cpu, prev_disk, prev_t = c, d, now
    time.sleep(max(0.1, a.interval - (time.time() - now)))
