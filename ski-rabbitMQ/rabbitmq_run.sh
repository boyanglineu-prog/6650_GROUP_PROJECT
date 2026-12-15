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

# The memory alarm settings live in a file on the HOST that is mounted into the container, so they survive re-creating the container.
# vm_memory_high_watermark: the broker blocks publishers when its memory passes this share of the RAM (default 0.4).
#   0.7 of a 2 GB node is about 1.3 GB: as high as is safe (the OS and Docker need the rest; above about 0.75 the kernel may kill the broker).
# vm_memory_high_watermark_paging_ratio: messages are paged to disk from this share of the watermark (default 0.5), so a higher
#   ratio keeps more of them in memory before paging starts.
mkdir -p "$HOME/rabbit-conf"
cat > "$HOME/rabbit-conf/20-memory.conf" <<'CONF'
vm_memory_high_watermark.relative = 0.7
vm_memory_high_watermark_paging_ratio = 0.8
CONF

docker run -d --name rabbit --restart unless-stopped \
  -p 5672:5672 -p 15672:15672 \
  -v "$HOME/rabbit-conf/20-memory.conf":/etc/rabbitmq/conf.d/20-memory.conf:ro \
  -e RABBITMQ_DEFAULT_USER=ski \
  -e RABBITMQ_DEFAULT_PASS="$PASSWORD" \
  rabbitmq:3-management

echo "started; wait for 'Server startup complete':  docker logs rabbit | tail"

# Memory alarm: set above (0.7, paging ratio 0.8) in a mounted config file. On the 2 GB node the earlier runs had it raised to 0.5 by hand
# inside the container, which was lost when the container was re-created. Check:  docker exec rabbit rabbitmqctl status | grep -i -A2 watermark
# A 2 GB swap file on the node (not in this script) is the safety net against an out-of-memory kill.
# The resort queues are declared by the servlet: durable, x-message-ttl 60 s, x-max-length 100000, x-overflow drop-head.
# The dead-letter queue skitrak.dlq (durable) is declared by the consumer.
