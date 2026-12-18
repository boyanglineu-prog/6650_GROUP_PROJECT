# SkiTrak (group project)

Lift-ride tracking for ski resorts. Skiers' swipes enter through web servers, pass through a message queue, and are stored in PostgreSQL. The system also serves skier stats and a live leaderboard, and a Concierge (an AI assistant) that answers a skier's questions and writes an end-of-day recap.

## Folders

- `ski-server/`: the web nodes (Java, Tomcat 9, behind a load balancer). They take swipe requests and publish them to RabbitMQ, serve the read endpoints (skier stats, metrics, leaderboard) and the WebSocket leaderboard, and accept Concierge questions over a WebSocket and queue them for the agent.
- `ski-rabbitMQ/`: the message broker node. It holds the queues between the servers and the consumer, and the Concierge job and result queues.
- `ski-redis/`: the Redis node: the shared result cache of the web servers (skier stats, leaderboard, active skiers). Only a cache: without it the servers read the database.
- `ski-consumer/`: the Java worker that reads swipes from RabbitMQ and writes them to the database in batches. It also computes the live leaderboard.
- `ski-database/`: the PostgreSQL node: schema, indexes, views, tuning and setup scripts, and scheduled backups to Amazon S3 with a verified restore (`backup/`).
- `ski-agent/`: the Concierge and Recap worker (Python). It takes jobs from RabbitMQ, calls tools and the model, and stores the answer.
- `ski-model/`: the model node: the course's mock LLM and its deploy scripts.
- `ski-client/`: the laptop side: the load-generating client, the JMeter tests and run scripts (including the Concierge test), the load-test and monitoring scripts, and the saved results.
  - JMeter tests: [`ski-client/jmeter/`](ski-client/jmeter/). `mixed.jmx` is the Part A swipe and stats load, and `concierge/concierge.jmx` and `concierge/post_checks.jmx` are the Part B Concierge load and post-load checks. The results of every run, one folder per run, are saved in [`ski-client/jmeter/results/`](ski-client/jmeter/results/).
- `resources/`: shared data files, for example `lift_vertical.json`.
- `report/`: the Assignment 4 report (Part A and Part B) and its figures.
- `transcripts/`: each member's Claude Code conversations. [`AI_USAGE.md`](AI_USAGE.md) is each member's reflection on how they used AI.

## Request paths

- Swipes and reads: user → `ski-server` → `ski-rabbitMQ` → `ski-consumer` → `ski-database`. Skier stats are cached in `ski-redis`.
- Concierge: user → `ski-server` (WebSocket) → `ski-rabbitMQ` → `ski-agent` → the model (`ski-model`); the answer goes back to the server holding the connection and is stored in the database.

## Documents

- [`report/`](report/): what we built, the optimizations and their measured results (Part A), and the Concierge (Part B).
- [`AI_USAGE.md`](AI_USAGE.md): the AI usage reflection of each team member.

Each folder has its own `README.md` with how to build and deploy that node.
