#!/bin/bash
# Starts RabbitMQ (with the management UI) in a container. Run once on the broker machine.
# The servlet declares the exchange and the queues itself when it starts, so nothing else is configured here.
#
#   5672  = AMQP (the ingest servers and the consumer connect here)
#   15672 = management web UI and HTTP API (the monitoring script reads queue metrics from it)
#
# Needs Docker:  sudo dnf install -y docker && sudo systemctl enable --now docker && sudo usermod -aG docker ec2-user
# The user is created here because the built-in "guest" user can only log in from localhost.
# --restart unless-stopped brings the broker back after a reboot (unless it was stopped by hand).

set -euo pipefail
PASSWORD="${1:?usage: $0 <password for the ski user>}"

docker run -d --name rabbit --restart unless-stopped \
  -p 5672:5672 -p 15672:15672 \
  -e RABBITMQ_DEFAULT_USER=ski \
  -e RABBITMQ_DEFAULT_PASS="$PASSWORD" \
  rabbitmq:3-management

echo "started; wait for 'Server startup complete':  docker logs rabbit | tail"

# Memory alarm: the broker blocks publishers when its memory passes vm_memory_high_watermark (default 0.4 of RAM).
# On the 2 GB node we raised it to 0.5 (about 1 GB) with a config file inside the container and restarted it:
# by adding the line  vm_memory_high_watermark.relative = 0.5  to a config file under /etc/rabbitmq/conf.d/ in the container (the exact
# file name used was not recorded) and running  docker restart rabbit  . The file lives in the container's writable layer:
# it survives stop/start but not re-creating the container.
# The resort queues are declared by the servlet: durable, x-message-ttl 60 s, x-max-length 100000, x-overflow drop-head.
# The dead-letter queue skitrak.dlq (durable) is declared by the consumer.
