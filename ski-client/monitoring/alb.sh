# The load balancer's address, in ONE place on the laptop: ALB_DNS in nodes.env (next to the run scripts, not committed).
# Source this file from a script that has cd'ed to load-tests/ (the run scripts do):
#     source ../monitoring/alb.sh
# It reads nodes.env, lets an ALB_DNS already in the environment win (ALB_DNS=<dns> bash run_...sh), and exports SKI_HOST,
# which the Java load client reads. It stops the script with a clear message if no address is set, so a stale address is never used.
# (The agent node's TOOLS_BASE is a setting of that node, in /etc/ski-agent.env, not of the laptop.)
_alb_from_env="${ALB_DNS:-}"
[ -f nodes.env ] && source nodes.env
ALB_DNS="${_alb_from_env:-${ALB_DNS:-}}"
export ALB_DNS
export SKI_HOST="${SKI_HOST:-$ALB_DNS}"
if [ -z "$SKI_HOST" ]; then
  echo "the load balancer address is not set: put ALB_DNS=<dns name> in load-tests/nodes.env (host only, no http://)"
  exit 1
fi
