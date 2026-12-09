# SkiTrak (group project)

Lift-ride tracking for ski resorts. Skiers' swipes enter through web servers, pass through a message queue, and are stored in PostgreSQL. The system also serves stats and a live leaderboard.

## Folders

- `ski-server/`: the web nodes (Java, Tomcat 9, behind a load balancer). They take swipe requests and publish them to RabbitMQ. They also serve the read endpoints (skier stats, metrics, leaderboard) and the WebSocket leaderboard.
- `ski-rabbitMQ/`: the message broker node. It holds the queues between the servers and the consumer.
- `ski-consumer/`: the Java worker that reads swipes from RabbitMQ and writes them to the database in batches. It also computes the live leaderboard.
- `ski-database/`: the PostgreSQL node: schema, indexes, views, tuning and setup scripts.
- `ski-client/`: the laptop side: the load-generating client, JMeter test plans, and monitoring scripts.
- `resources/`: shared data files, for example `lift_vertical.json`.

Not in this repo: the agent (`ski-agent`) and the model (`ski-model`). Other group members handle those components.

## Request path

user → `ski-server` → `ski-rabbitMQ` → `ski-consumer` → `ski-database`

Each folder has its own `README.md` with how to build and deploy that node.
