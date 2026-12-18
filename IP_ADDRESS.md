# Node addresses

Current deployment: the new version, with Redis (public IPs updated 2026-12-17 after a second cluster restart). The public IPs are for SSH and the load-test scripts from the laptop;
the nodes talk to each other over the private IPs. The public IPs change after an instance is stopped and started (a reboot keeps them).

**ALB DNS name:** `ski-alb-622641663.us-west-2.elb.amazonaws.com`

| node | public IP | private IP |
|---|---|---|
| server1 | `35.87.157.30` | `172.31.36.97` |
| server2 | `35.91.71.144` | `172.31.35.71` |
| server3 | `35.88.65.135` | `172.31.35.132` |
| server4 | `32.185.252.86` | `172.31.45.31` |
| rabbitMQ | `54.214.221.166` | `172.31.43.49` |
| consumer | `34.213.185.13` | `172.31.40.137` |
| DB | `35.92.219.248` | `172.31.32.232` |
| Redis | `35.160.67.48` | `172.31.44.158` |
| agent + mock model | `35.90.57.210` | `172.31.40.105` |
