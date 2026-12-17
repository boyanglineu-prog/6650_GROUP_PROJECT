# Node addresses

Current deployment: the new version, with Redis (public IPs updated 2026-12-17 after the cluster restart). The public IPs are for SSH and the load-test scripts from the laptop;
the nodes talk to each other over the private IPs. The public IPs change after an instance is stopped and started (a reboot keeps them).

**ALB DNS name:** `ski-alb-622641663.us-west-2.elb.amazonaws.com`

| node | public IP | private IP |
|---|---|---|
| server1 | `34.219.232.18` | `172.31.36.97` |
| server2 | `35.88.29.205` | `172.31.35.71` |
| server3 | `54.188.137.19` | `172.31.35.132` |
| server4 | `16.148.180.231` | `172.31.45.31` |
| rabbitMQ | `44.255.41.14` | `172.31.43.49` |
| consumer | `44.244.3.81` | `172.31.40.137` |
| DB | `35.91.174.7` | `172.31.32.232` |
| Redis | `35.93.219.93` | `172.31.44.158` |
| agent + mock model | `35.90.238.161` | `172.31.40.105` |
