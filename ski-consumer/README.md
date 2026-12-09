# Consumer node (1 x EC2, Java)

Takes swipes from the ten resort queues, keeps the in-memory leaderboard and broadcasts it, and writes the aggregates to PostgreSQL in batches (write-behind).

| folder / file | what it is |
|---|---|
| `pom.xml`, `src/` | the Java source; `mvn package` builds `target/ski-consumer.jar` (a runnable jar with its libraries) |
| `deploy/ski-consumer.env.example` | every setting of the consumer, as `/etc/ski-consumer.env` (`chmod 600`): broker and database, the three thread pools, batch 500 / 100 ms, backpressure, retries, circuit breaker, `SKIER_DAY_INDEXES` |
| `deploy/ski-consumer.service` | runs the jar as a systemd service and restarts it if it stops |
| `deploy/deploy_consumer.sh` | uploads a new jar from the laptop, restarts the service and waits for `/health` |

**Control endpoints** (port 8081, not public): `GET /health`, `POST /reset` (empties the tables and counters), `POST /dbconfig?batch=N&flushMs=M`, `POST /dlq/replay`.

**Switch:** `SKIER_DAY_INDEXES=on|off` creates or drops the two secondary indexes on `skier_day` when the consumer starts (restart it after changing). The same can be done without a restart with `../ski-database/indexes_off.sql` and `indexes_on.sql`.

## Deploy

**Needs:** Java 11 or newer at `/usr/bin/java`; the user `ec2-user`. RabbitMQ and PostgreSQL must be reachable by their **private** addresses (the consumer creates the tables and views itself at startup and waits for the broker; until then `/health` says it is not healthy).
**Port:** 8081 (health and control), open only to your IP. Nothing else listens.

**First time:**
1. `sudo mkdir -p /opt/ski-consumer`
2. Copy `deploy/ski-consumer.env.example` to `/etc/ski-consumer.env`, replace the placeholders, `sudo chmod 600 /etc/ski-consumer.env`.
3. `sudo cp deploy/ski-consumer.service /etc/systemd/system/ && sudo systemctl daemon-reload && sudo systemctl enable ski-consumer`

**Every new build** (from the laptop): `mvn package` here, then `bash deploy/deploy_consumer.sh <key.pem> target/ski-consumer.jar <consumer-ip>`.

**Changing a setting:** edit `/etc/ski-consumer.env`, then `sudo systemctl restart ski-consumer`. A restart also applies `SKIER_DAY_INDEXES` (creates or drops the two secondary indexes).

**Check:** `curl http://localhost:8081/health` shows `"healthy":true` and `"connected":true`; after a load test `"swipesProcessed"` equals the number of swipes sent.
