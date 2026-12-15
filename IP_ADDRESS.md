# Node addresses

Current deployment: the new version, with Redis (updated 2026-12-15). The public IPs are for SSH and the load-test scripts from the laptop;
the nodes talk to each other over the private IPs. The public IPs change after an instance is stopped and started (a reboot keeps them).

**ALB DNS name:** `ski-alb-622641663.us-west-2.elb.amazonaws.com`

| node | public IP | private IP |
|---|---|---|
| server1 | `16.146.92.126` | `172.31.36.97` |
| server2 | `54.244.185.135` | `172.31.35.71` |
| server3 | `54.200.213.251` | `172.31.35.132` |
| server4 | `52.12.97.70` | `172.31.45.31` |
| rabbitMQ | `44.251.116.131` | `172.31.43.49` |
| consumer | `54.202.173.200` | `172.31.40.137` |
| DB | `52.36.237.202` | `172.31.32.232` |
| Redis | `44.246.162.16` | `172.31.44.158` |
