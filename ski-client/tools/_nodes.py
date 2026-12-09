"""Reads KEY=VALUE lines of load-tests/nodes.env (the environment wins). Used by the tools in this folder."""
import os


def load(keys=("ALB_DNS", "AGENT_IP")):
    values = {}
    here = os.path.dirname(os.path.abspath(__file__))
    for path in (os.path.join(here, "..", "load-tests", "nodes.env"), "nodes.env"):
        if os.path.exists(path):
            with open(path) as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        values[k.strip()] = v.strip()
            break
    for k in keys:
        if os.environ.get(k):
            values[k] = os.environ[k]
    return values


def default_ws_url():
    alb = load().get("ALB_DNS")
    return "ws://%s/ski-servlet/concierge-ws" % alb if alb else None
