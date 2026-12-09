# RabbitMQ node (1 x EC2, RabbitMQ in Docker)

| file | what it does |
|---|---|
| `rabbitmq_run.sh` | starts RabbitMQ with the management UI in a Docker container: `bash rabbitmq_run.sh '<password>'`. AMQP on 5672, management on 15672, user `ski`, restarts after a reboot. The comments at the end explain the raised memory watermark and the queue settings. |

The broker holds no code of ours. The queues are declared by the programs that use them:
- `resort.1` to `resort.10` (durable; message TTL 60 s, maximum length 100,000, overflow `drop-head`): declared by the servlet, read by the consumer;
- `skitrak.dlq`: declared by the consumer (batches the database rejects);
- `concierge.jobs` (durable): declared by the servlet and the agent; the concierge jobs;
- `concierge.results` (a direct exchange, not durable) and one queue per ingest node, `concierge.results.<server id>` (exclusive, deleted when the node disconnects, messages expire after 30 s): the answers that the agent sends to the node that holds the request, only when `CONCIERGE_NOTIFY=on`;
- the leaderboard fanout exchange: the consumer publishes, each ingest node subscribes.

Use the **private** address of this node in every other node's settings. The load tests copy `../ski-client/monitoring/sampler.py` here to record the container's CPU and memory.

## Deploy

**Needs:** Docker: `sudo dnf install -y docker && sudo systemctl enable --now docker && sudo usermod -aG docker ec2-user` (then log in again). Start this node first, together with the database.
**Ports:** 5672 (AMQP) open to the ingest nodes, the consumer and the agent node; 15672 (management UI) open to your IP.

**Steps:**
1. Copy the script: `scp -i <key.pem> rabbitmq_run.sh ec2-user@<node-ip>:~`
2. On the node: `bash rabbitmq_run.sh '<password for the ski user>'`
3. Wait for the start: `docker logs rabbit | tail` shows "Server startup complete".

**Raising the memory limit (small node):** on a 2 GB node the broker's memory alarm was raised to 0.5 of RAM by hand (the comments at the end of the script say how; it is not scripted and is lost if the container is re-created, not if it is stopped and started).

**Check:** `docker ps` lists `rabbit`; the management UI at `http://<node-ip>:15672` (user `ski`) opens. The queues appear when the first program that uses them starts: `resort.1` to `resort.10` (ingest node), `skitrak.dlq` (consumer), `concierge.jobs` (ingest node and agent).
