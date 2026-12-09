# Load balancer (AWS Application Load Balancer) setup

Client -> ALB -> [ingest servers] -> queue -> consumer -> (backplane) -> WebSocket subscribers

All values below are the ones required by the assignment. Check each against the console before you submit.

## 1. Ingest nodes

1. Get one node fully working: Tomcat as a systemd service (`tomcat.service`), `setenv.sh` with the broker's private IP,
   the WAR deployed. Reboot it once and check that `curl http://localhost:8080/ski-servlet/health` answers by itself.
2. Create an AMI from it (**Actions, Image and templates, Create image**). The AMI carries Java, Tomcat, the service and
   `setenv.sh`. It also carries the WAR of that moment, so deploy newer WARs with `deploy_tomcat.sh`.
3. Launch more nodes from **My AMIs**, same instance type, key pair and security group, each in a **different
   Availability Zone** (different subnet).

## 2. Target group `ski-tg`

| Setting | Value |
|---|---|
| Target type / protocol / port | instances, HTTP, 8080 (protocol version HTTP1, needed for WebSocket) |
| Health check path | `/ski-servlet/health` (the servlet's `/health` endpoint under the application's context path) |
| Interval / timeout | 30 s / 5 s |
| Healthy / unhealthy threshold | 2 / 3 |
| Stickiness | on, **load balancer generated cookie**, duration 1 hour |
| Targets | every ingest node, port 8080 |

A failing node leaves rotation after 3 failed checks (about 90 s) and returns after 2 passes (about 60 s).

## 3. Load balancer `ski-alb`

| Setting | Value |
|---|---|
| Scheme | internet-facing, IPv4 |
| Subnets | at least two Availability Zones, each containing nodes |
| Listener | HTTP :80, forward to `ski-tg` |
| **Idle timeout** | **120 s** (above the required 60 s; the leaderboard connection can be silent between updates) |
| WebSocket | nothing to enable: the ALB forwards the HTTP `Upgrade` handshake and then keeps that connection on the same target |

## 4. Security groups

| Group | Inbound |
|---|---|
| `ski-alb-sg` (the ALB) | TCP 80 from the test clients |
| ingest nodes | TCP 8080 **from `ski-alb-sg`** (the health checks and the traffic), and from the admin IP for direct tests; TCP 22 from the admin IP |
| broker | TCP 5672 from the ingest nodes' and the consumer's security groups, TCP 15672 from the admin IP |
| consumer | TCP 8081 from the admin IP (health and metrics) |

## 5. Client settings

```
SKI_BASE_URL=http://<alb-dns-name>/ski-servlet
SKI_WS_URL=ws://<alb-dns-name>/ski-servlet/leaderboard
```

## 6. Checks

- Target group, **Targets** tab: every node `healthy`.
- `curl -i http://<alb-dns-name>/ski-servlet/health` returns 200.
- **Distribution:** `curl http://<node-ip>:8080/ski-servlet/stats` on each node after a run (POST counts should be close),
  and CloudWatch `RequestCountPerTarget` for the target group.
- **Failover:** `sudo systemctl stop tomcat` on one node during a run. After about 90 s the target group marks it
  `unhealthy` and sends everything to the others; clients retry the few failed requests (`SwipeClient` retries 5 times with backoff).
- **WebSocket stickiness:** connect `wscat -c ws://<alb-dns-name>/ski-servlet/leaderboard/3`, keep it open past the idle timeout and
  send swipes for resort 3: updates keep arriving on the same connection.

## 7. Assignment 4 additions

- **The agent node calls the load balancer** for its tool calls (`GET /skiers/{id}/stats`, `GET /resorts/{id}/leaderboard`): add an inbound rule `TCP 80` from the agent node's security group to `ski-alb-sg`. Those calls are rate limited like any other client's.
- **Held requests:** A question on `/concierge-ws` is held by the server for up to `CONCIERGE_WAIT_MS` (15 s) while the agent works; the WebSocket connection stays open, and the load balancer's idle timeout (120 s) is far above the 55 s ping. Nothing has to change on the load balancer. Stickiness is not needed for the concierge: any server can answer `GET /concierge/{jobId}`, because the answer is in the database.
- **Recreating the load balancer** (it was deleted to stop the daily charge): create it with the settings above, register the same target group `ski-tg` (it can be kept while the load balancer is deleted), and note that the DNS name changes. Use the new name in the agent's `TOOLS_BASE` and as `-Jhost=` in the JMeter runs.
- **Extra security-group rules for the new nodes:** agent → RabbitMQ 5672, PostgreSQL 5432, model node 9000; ingest nodes → PostgreSQL 5432 (they already read it); your IP → agent 8090.
