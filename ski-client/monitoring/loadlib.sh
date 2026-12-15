# Shared by run_load_test.sh and run_endurance.sh (source this file; do not run it).
# Needs nodes.env (CONSUMER_IP, DB_IP, RABBIT_IP) next to the scripts.

if [ ! -f nodes.env ]; then echo "missing nodes.env (copy nodes.env.example and fill in the node IPs)"; exit 1; fi
source "$(dirname "${BASH_SOURCE[0]}")/alb.sh"   # reads nodes.env, sets ALB_DNS and SKI_HOST (see alb.sh)
KEY="${SSH_KEY:-$HOME/CS/NEU_6650/cs6650-lab1-key.pem}"   # SSH_KEY in nodes.env; the old key is the default
OPTS="-o BatchMode=yes -o StrictHostKeyChecking=accept-new -o LogLevel=ERROR -i $KEY"
: "${CONSUMER_IP:?set CONSUMER_IP in nodes.env}" "${DB_IP:?set DB_IP in nodes.env}" "${RABBIT_IP:?set RABBIT_IP in nodes.env}"

node_ssh() { local ip=$1; shift; ssh -n $OPTS ec2-user@$ip "$@"; }

# copy the sampler to the three nodes and start it there (in the background, output to /tmp/<name>.csv)
start_monitors() {
  local interval=$1
  for ip in $CONSUMER_IP $DB_IP $RABBIT_IP; do scp $OPTS ../monitoring/sampler.py ec2-user@$ip:/tmp/sampler.py > /dev/null || exit 1; done
  # the old sampler is stopped in a SEPARATE ssh call: in the same call, pkill would also match the shell that is running it
  for ip in $CONSUMER_IP $DB_IP $RABBIT_IP; do node_ssh $ip "pkill -f '[s]ampler.py'; true"; done
  node_ssh $DB_IP       "nohup python3 /tmp/sampler.py --out /tmp/db.csv --interval $interval --pg pg > /tmp/sampler.log 2>&1 < /dev/null &"
  node_ssh $CONSUMER_IP "nohup python3 /tmp/sampler.py --out /tmp/consumer.csv --interval $interval --consumer > /tmp/sampler.log 2>&1 < /dev/null &"
  node_ssh $RABBIT_IP   "nohup python3 /tmp/sampler.py --out /tmp/rabbit.csv --interval $interval --docker rabbit > /tmp/sampler.log 2>&1 < /dev/null &"
}

# check that each sampler really started (a failed start would silently give an empty summary)
check_monitors() {
  sleep 4
  for pair in "$DB_IP:db" "$CONSUMER_IP:consumer" "$RABBIT_IP:rabbit"; do
    ip=${pair%%:*}; name=${pair##*:}
    if ! node_ssh $ip "test -s /tmp/$name.csv"; then
      echo "sampler on $name node did not start; log:"; node_ssh $ip "cat /tmp/sampler.log"; exit 1
    fi
  done
}

# stop the samplers and copy their CSV files into the result folder $1
stop_monitors() {
  local out=$1
  for ip in $CONSUMER_IP $DB_IP $RABBIT_IP; do node_ssh $ip "pkill -f '[s]ampler.py'; true"; done
  scp $OPTS ec2-user@$DB_IP:/tmp/db.csv "$out/db.csv" > /dev/null
  scp $OPTS ec2-user@$CONSUMER_IP:/tmp/consumer.csv "$out/consumer.csv" > /dev/null
  scp $OPTS ec2-user@$RABBIT_IP:/tmp/rabbit.csv "$out/rabbit.csv" > /dev/null
}

reset_consumer() { node_ssh $CONSUMER_IP "curl -s -X POST localhost:8081/reset > /dev/null"; }
