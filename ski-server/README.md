# Ingest node (4 x EC2, Tomcat 9, behind the Application Load Balancer)

The servers that users talk to. One WAR (`ski-servlet`, context path `/ski-servlet`) holds every endpoint, and no node differs from another.

| folder / file | what it is |
|---|---|
| `pom.xml`, `src/`, `web/` | the Java source and `web.xml`; `mvn package` builds `target/ski-servlet-1.0-SNAPSHOT.war` |
| `deploy/setenv.sh.example` | every setting of the servlet, as `/opt/tomcat9/bin/setenv.sh` (`chmod +x`): the broker, the database (reads and the job table), the pools, the rate limits, the Redis cache node, the cache switch, the concierge settings |
| `deploy/tomcat.service` | runs Tomcat 9 as a systemd service |
| `deploy/deploy_tomcat.sh` | rolling deploy of a new WAR from the laptop, one node at a time, waiting for `/health` before the next |
| `tools/JobWaiterCheck.java` | a container-free check of the waiter (`JobWaiter`: the notification path and both kinds of waiting question), with the commands to run it in its header |
| `deploy/alb_setup.md` | the load balancer in front of these nodes: target group, listener, security groups, checks |

**Endpoints:** `POST /skiers/...` (publishes a swipe to RabbitMQ), `GET /skiers/{id}/stats`, `GET /metrics`, `GET /stats`, `GET /health`, `GET /concierge/{jobId}` and `GET /concierge/status` (read-only: a late answer, and queue counters), `GET /resorts/{id}/leaderboard`, and the WebSockets `/leaderboard/{resortID}` and `/concierge-ws` (the only way to ask the concierge a question; there is no HTTP POST: the user talks to the server over the WebSocket, the server to the agent through the queue; see `../network_flows.txt`).

**Redis cache:** with `REDIS_HOST` (and `REDIS_PASSWORD`) set, the result caches (stats, leaderboard, active skiers) live in the Redis node (`../ski-redis/`), shared by all four servers; without it each server keeps its own in memory. If Redis is down the server reads PostgreSQL as before.

**Switches:** `STATS_CACHE_TTL_MS` (0 = no cache for `GET /skiers/{id}/stats`, 5000 = answers reused for 5 s), `LEADERBOARD_CACHE_TTL_MS` (the leaderboard cache, default 1000, 0 = off) and `ACTIVE_CACHE_TTL_MS` (the active-skiers count in `/metrics`, default 5000, 0 = off), `CONCIERGE_NOTIFY` (`off` = the server polls the job table, `on` = the agent sends the answer to the server that holds the request; the poll becomes a slow fallback, `only` = the same but the server never reads the job table), `CONCIERGE_*` (wait limit, polling interval, caps). Restart Tomcat after changing `setenv.sh`.

## Deploy

**Needs:** Java 11 or newer (the code targets 11) and Tomcat 9 in `/opt/tomcat9`, run as the systemd service `tomcat`. RabbitMQ and PostgreSQL must be up first (the servlet starts without them, but requests answer 503).
**Port:** Tomcat 8080, open to the load balancer's security group (and to your IP for direct tests). The agent node's tool calls and your tests go through the load balancer on port 80.

**First time, on one node** (then make an AMI of it for the others, see `deploy/alb_setup.md`):
1. Install Tomcat 9 under `/opt/tomcat9` and Java 11+.
2. `sudo cp deploy/tomcat.service /etc/systemd/system/ && sudo systemctl daemon-reload && sudo systemctl enable tomcat`
3. Copy `deploy/setenv.sh.example` to `/opt/tomcat9/bin/setenv.sh`, replace the placeholders (broker and database **private** addresses, passwords), `chmod +x`.

**Every new build** (from the laptop): `mvn package` here, then
`bash deploy/deploy_tomcat.sh <key.pem> target/ski-servlet-1.0-SNAPSHOT.war <node-ip> [<node-ip> ...]`
(it stops Tomcat, replaces the WAR and the compiled cache, starts it, and waits up to 90 s for `/health` before the next node).

**Changing a setting:** edit `/opt/tomcat9/bin/setenv.sh` on every node, then `sudo systemctl restart tomcat`. The settings must be the same on all four nodes (the cache TTL, the rate limits).

**Check:** `curl http://<node-ip>:8080/ski-servlet/health` answers 200; `curl http://<node-ip>:8080/ski-servlet/concierge/status` shows the job queue depth; `GET /ski-servlet/metrics` shows the cache settings (`cache.backend`, `cache.skierStatsTtlMs`, and with Redis `cache.redisBreaker`). Behind the load balancer: every target `healthy`.
