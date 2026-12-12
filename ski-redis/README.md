# Redis node (1 x EC2, Redis in Docker)

| file | what it does |
|---|---|
| `redis_run.sh` | starts Redis in a Docker container: `bash redis_run.sh '<password>'`. Port 6379, password required, 512 MB limit with least-recently-used removal, no persistence, restarts after a reboot. |

Redis holds the **result cache** of the ingest servers, in one shared copy (before, each of the four servers had its own):

| key | value | TTL | used by |
|---|---|---|---|
| `ski:stats:<skierID>` | the whole answer of `GET /skiers/{id}/stats` | `STATS_CACHE_TTL_MS` (0 = this cache is off) | `GET /skiers/{id}/stats` |
| `ski:lb:<resort>:<day>:<n>` | the top-N of a resort and day | 1 s | `GET /resorts/{id}/leaderboard`, `/metrics` |
| `ski:active:<fromMinute>:<toMinute>` | the number of active skiers | 5 s | `/metrics` |

It is **only a cache**. The consumer and the broker do not use it, and nothing in it is the only copy of any data. If this node is down, slow or empty, the servers read PostgreSQL as if there were no cache (a short timeout of 200 ms, then a circuit breaker skips Redis for 5 s after 3 failures in a row), so the reads get slower but do not fail.

Use the **private** address of this node in the ingest servers' settings (`REDIS_HOST`, `REDIS_PASSWORD`; see `../ski-server/deploy/setenv.sh.example`). Without `REDIS_HOST` a server keeps its caches in its own memory.

## Deploy

**Needs:** Docker: `sudo dnf install -y docker && sudo systemctl enable --now docker && sudo usermod -aG docker ec2-user` (then log in again). A `t3.small` is more than enough.
**Ports:** 6379 open to the ingest nodes only (security group), not to the internet and not to your laptop.

**Steps:**
1. Copy the script: `scp -i <key.pem> redis_run.sh ec2-user@<node-ip>:~`
2. On the node: `bash redis_run.sh '<password>'`
3. Check: `docker exec redis redis-cli -a '<password>' ping` answers `PONG`.
4. On every ingest node add `REDIS_HOST=<private ip>` and `REDIS_PASSWORD=<password>` to `setenv.sh` and restart Tomcat.
5. Check: `GET /ski-servlet/metrics` shows `cache.backend` = `redis`, `cache.redisBreaker` = `CLOSED` and the hit and miss counters.

**Look at the cache:** `docker exec redis redis-cli -a '<password>' --scan --pattern 'ski:*' | head`; `docker exec redis redis-cli -a '<password>' info stats | grep keyspace` (hits and misses of the whole cluster); `docker exec redis redis-cli -a '<password>' info memory | grep used_memory_human`.

**Clear the cache** (for a clean measurement): `docker exec redis redis-cli -a '<password>' flushall`.
