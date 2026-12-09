# Laptop (your machine, not an EC2 node)

Everything that runs on the laptop: it builds the load client, starts and stops the node samplers over SSH, drives the load, and summarizes the results. The scripts use the key `~/CS/NEU_6650/cs6650-lab1-key.pem` and the node addresses **and the load balancer's DNS name (`ALB_DNS`)** in `load-tests/nodes.env` (copy `monitoring/nodes.env.example`; the file holds real addresses and is not committed). `ALB_DNS` is the only place on the laptop where the load balancer's address is set; every tool here reads it (the agent node's `TOOLS_BASE` is a setting of that node, in `/etc/ski-agent.env`).

| folder | what it is |
|---|---|
| `client/` | the Java load client (`SwipeClient`, `EnduranceClient`); `mvn package` builds `target/ski-client-1.0-SNAPSHOT.jar` |
| `monitoring/` | `sampler.py` (copied to the database, consumer and RabbitMQ nodes by the run scripts), `loadlib.sh`, `summarize_load.py`, `make_charts.py`, `readload.py`, `concierge_sampler.py` |
| `load-tests/` | the Assignment 3 experiment scripts (`run_*.sh`), the JMeter plans (`skier_stats.jmx`, `concierge_ws.jmx`) with `run_jmeter.sh` and `summarize_jtl.py`, `results/` and `charts/` |
| `tools/` | `concierge_ws_client.py` (chat with the concierge over the WebSocket) and `concierge_ws_load.py` (the WebSocket load driver); `pip install -r tools/requirements.txt` |
| `keepalive.sh` | pings the load balancer's health URL every 10 s (the address is `ALB_DNS` from `load-tests/nodes.env`) |
