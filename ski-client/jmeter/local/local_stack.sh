#!/bin/bash
# The whole system on one laptop, for trying the JMeter test before EC2 (numbers from it are not for the report).
#
#   bash local_stack.sh build     # mvn package: ski-server (WAR) and ski-consumer (jar)
#   bash local_stack.sh start     # PostgreSQL :55432, RabbitMQ :5672 (Docker), consumer :8081, Tomcat :8080
#   bash local_stack.sh status
#   bash local_stack.sh stop
#
#   LOCAL_PG=docker bash local_stack.sh start   # the database in Docker instead, set up as on EC2: postgres:16, user and
#                                               # database ski, ski-database/postgresql_tuning.sql; port 55434
# Switching database: run stop first (the consumer and the servers keep the database they were started with).
#
# Everything lives in $SKI_LOCAL (default ~/skitrak-local): the PostgreSQL data folder, logs, and local.env with the
# generated local RabbitMQ password (mode 600, never printed). Ports are bound to 127.0.0.1 only.
# Needs: Java 17 or 21, Maven, PostgreSQL server binaries (initdb, pg_ctl; any version 14+), Docker running, and
# Tomcat 9 unpacked in $TOMCAT_HOME (default $SKI_LOCAL/apache-tomcat-9.0.125).
# The servers get very high read rate limits here, so the test is never answered 429.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../../.." && pwd)"
SKI_LOCAL="${SKI_LOCAL:-$HOME/skitrak-local}"
TOMCAT_HOME="${TOMCAT_HOME:-$SKI_LOCAL/apache-tomcat-9.0.125}"
RABBIT_NAME=skitrak-rabbit
PG_CONTAINER=skitrak-pg16
die() { echo "ERROR: $*" >&2; exit 1; }
say() { echo "[$(date +%H:%M:%S)] $*"; }
LOCAL_PG="${LOCAL_PG:-brew}"
case "$LOCAL_PG" in
  brew) PG_PORT="${PG_PORT:-55432}" ;;      # a PostgreSQL cluster from the Homebrew (or other local) binaries
  docker) PG_PORT="${PG_PORT:-55434}" ;;    # PostgreSQL 16 in Docker, as on EC2
  *) die "LOCAL_PG must be brew or docker" ;;
esac

if [ -z "${APP_JAVA_HOME:-}" ]; then
  APP_JAVA_HOME=$(/usr/libexec/java_home -v 21 2> /dev/null || /usr/libexec/java_home -v 17 2> /dev/null || echo "${JAVA_HOME:-}")
fi
[ -x "$APP_JAVA_HOME/bin/java" ] || die "no Java 17/21 found: set APP_JAVA_HOME"
if [ -z "${PG_BIN:-}" ]; then
  for d in /opt/homebrew/opt/postgresql@17/bin /opt/homebrew/opt/postgresql@16/bin /usr/lib/postgresql/16/bin; do
    [ -x "$d/pg_ctl" ] && { PG_BIN=$d; break; }
  done
  [ -n "${PG_BIN:-}" ] || PG_BIN=$(dirname "$(command -v pg_ctl 2> /dev/null || echo /missing/pg_ctl)")
fi
PGDATA="$SKI_LOCAL/pgdata"
WAR="$REPO/ski-server/target/ski-servlet-1.0-SNAPSHOT.war"
JAR="$REPO/ski-consumer/target/ski-consumer.jar"
mkdir -p "$SKI_LOCAL/logs"

wait_for() {   # wait_for <seconds> <description> <command...>
  local n=$1 what=$2; shift 2
  for _ in $(seq 1 "$n"); do "$@" > /dev/null 2>&1 && return 0; sleep 1; done
  die "$what did not come up within $n s"
}

secrets() {   # creates local.env once: a random local password for RabbitMQ (PostgreSQL uses trust on localhost)
  if [ ! -f "$SKI_LOCAL/local.env" ]; then
    (umask 077; echo "RABBIT_PASSWORD=$(openssl rand -hex 16)" > "$SKI_LOCAL/local.env")
  fi
  # shellcheck disable=SC1091
  source "$SKI_LOCAL/local.env"
}

build() {
  for m in ski-server ski-consumer; do
    say "building $m"
    (cd "$REPO/$m" && JAVA_HOME="$APP_JAVA_HOME" mvn -q -DskipTests package) || die "build of $m failed"
  done
  ls -l "$WAR" "$JAR"
}

start_pg() {
  [ -x "$PG_BIN/pg_ctl" ] || die "pg_ctl not found: set PG_BIN"
  if [ ! -f "$PGDATA/PG_VERSION" ]; then
    say "creating a PostgreSQL cluster in $PGDATA (local connections trusted, localhost only)"
    # LC_ALL=C: on macOS initdb and the server refuse to start when the shell's locale settings are not a valid locale
    LC_ALL=C "$PG_BIN/initdb" -D "$PGDATA" -U postgres --auth=trust --locale=C --encoding=UTF8 > "$SKI_LOCAL/logs/initdb.log" || die "initdb failed"
  fi
  if ! "$PG_BIN/pg_ctl" -D "$PGDATA" status > /dev/null 2>&1; then
    LC_ALL=C "$PG_BIN/pg_ctl" -D "$PGDATA" -l "$SKI_LOCAL/logs/postgres.log" -w \
      -o "-p $PG_PORT -k $PGDATA -c listen_addresses=localhost" start > /dev/null || die "PostgreSQL did not start (logs/postgres.log)"
  fi
  local psql=("$PG_BIN/psql" -h localhost -p "$PG_PORT" -U postgres -d postgres -At)
  [ "$("${psql[@]}" -c "SELECT 1 FROM pg_roles WHERE rolname='ski'")" = 1 ] || "${psql[@]}" -c "CREATE ROLE ski LOGIN" > /dev/null
  [ "$("${psql[@]}" -c "SELECT 1 FROM pg_database WHERE datname='ski'")" = 1 ] || "${psql[@]}" -c "CREATE DATABASE ski OWNER ski" > /dev/null
  say "PostgreSQL up on localhost:$PG_PORT (database ski)"
}

start_pg_docker() {   # what ski-database/setup_postgres.sh does on EC2, but trust on 127.0.0.1 instead of a password
  docker info > /dev/null 2>&1 || die "Docker is not running: start Docker Desktop"
  if docker container inspect "$PG_CONTAINER" > /dev/null 2>&1; then
    docker start "$PG_CONTAINER" > /dev/null || die "docker start $PG_CONTAINER failed"
  else
    say "creating the PostgreSQL 16 container $PG_CONTAINER (data in the Docker volume skitrak-pg16-data)"
    docker run -d --name "$PG_CONTAINER" -p "127.0.0.1:$PG_PORT:5432" -v skitrak-pg16-data:/var/lib/postgresql/data \
      -e POSTGRES_USER=ski -e POSTGRES_DB=ski -e POSTGRES_HOST_AUTH_METHOD=trust postgres:16 > /dev/null || die "docker run failed"
    # the image's first start runs a temporary server on the socket only; TCP answers once the real server is up
    wait_for 90 "PostgreSQL 16 (docker logs $PG_CONTAINER)" docker exec "$PG_CONTAINER" pg_isready -h 127.0.0.1 -U ski -d ski
    docker exec -i "$PG_CONTAINER" psql -X -q -U ski -d ski -v ON_ERROR_STOP=1 < "$REPO/ski-database/postgresql_tuning.sql" ||
      die "the EC2 tuning (ski-database/postgresql_tuning.sql) failed"
    docker restart "$PG_CONTAINER" > /dev/null   # shared_buffers takes effect only after a restart
  fi
  wait_for 90 "PostgreSQL 16 (docker logs $PG_CONTAINER)" docker exec "$PG_CONTAINER" pg_isready -h 127.0.0.1 -U ski -d ski
  say "PostgreSQL $(docker exec "$PG_CONTAINER" psql -X -At -U ski -d ski -c 'SHOW server_version' | cut -d' ' -f1) in Docker" \
    "($PG_CONTAINER, shared_buffers $(docker exec "$PG_CONTAINER" psql -X -At -U ski -d ski -c 'SHOW shared_buffers')) on localhost:$PG_PORT (database ski)"
}

# the consumer and the servers keep the database they were started with: refuse to mix two databases
check_same_db() {
  local want="jdbc:postgresql://localhost:$PG_PORT/ski" have
  have=$(grep -h '^DB_URL=' "$SKI_LOCAL/consumer.env" 2> /dev/null | cut -d= -f2)
  if [ -n "$have" ] && [ "$have" != "$want" ] && { curl -s -m 2 localhost:8081/health > /dev/null ||
       curl -s -m 2 -o /dev/null localhost:8080/ski-servlet/health; }; then
    die "the consumer/servers are running against $have, not $want: run  bash local_stack.sh stop  first"
  fi
}

start_rabbit() {
  docker info > /dev/null 2>&1 || die "Docker is not running: start Docker Desktop"
  if docker container inspect "$RABBIT_NAME" > /dev/null 2>&1; then
    docker start "$RABBIT_NAME" > /dev/null
  else
    # --user 999 (the image's rabbitmq user): as root, Docker Desktop on macOS could not read the Erlang cookie (eacces)
    docker run -d --name "$RABBIT_NAME" --user 999:999 -p 127.0.0.1:5672:5672 -p 127.0.0.1:15672:15672 \
      -e RABBITMQ_DEFAULT_USER=ski -e RABBITMQ_DEFAULT_PASS="$RABBIT_PASSWORD" rabbitmq:3-management > /dev/null || die "docker run failed"
  fi
  wait_for 90 "RabbitMQ" docker exec "$RABBIT_NAME" rabbitmq-diagnostics -q check_port_connectivity
  say "RabbitMQ up on localhost:5672 (management UI http://localhost:15672, user ski)"
}

app_env() {   # the settings shared by the consumer and the servers (local values)
  cat << EOF
RABBITMQ_HOST=localhost
RABBITMQ_PORT=5672
RABBITMQ_USER=ski
RABBITMQ_PASSWORD=$RABBIT_PASSWORD
DB_URL=jdbc:postgresql://localhost:$PG_PORT/ski
DB_USER=ski
DB_PASSWORD=unused-local-trust
EOF
}

start_consumer() {
  [ -f "$JAR" ] || die "no $JAR: run  bash local_stack.sh build"
  if curl -s -m 2 localhost:8081/health > /dev/null; then say "consumer already running"; return; fi
  # the deployment's consumer settings, with local addresses and the local password
  (umask 077; { grep -v -E '^(#|$|RABBITMQ_|DB_URL|DB_USER|DB_PASSWORD)' "$REPO/ski-consumer/deploy/ski-consumer.env.example"; app_env; } > "$SKI_LOCAL/consumer.env")
  (
    set -a; source "$SKI_LOCAL/consumer.env"; set +a
    exec nohup "$APP_JAVA_HOME/bin/java" -jar "$JAR"
  ) >> "$SKI_LOCAL/logs/consumer.log" 2>&1 < /dev/null &   # appended: a restart keeps the earlier log
  echo $! > "$SKI_LOCAL/consumer.pid"
  wait_for 60 "the consumer (logs/consumer.log)" curl -sf -m 2 localhost:8081/health
  say "consumer up (health http://localhost:8081/health)"
}

start_tomcat() {
  [ -x "$TOMCAT_HOME/bin/catalina.sh" ] || die "Tomcat 9 not found in $TOMCAT_HOME: set TOMCAT_HOME"
  [ -f "$WAR" ] || die "no $WAR: run  bash local_stack.sh build"
  if curl -s -m 2 -o /dev/null localhost:8080/ski-servlet/health; then say "Tomcat already running"; return; fi
  (umask 077; {
    echo "# written by local_stack.sh (local values only)"
    app_env | sed 's/^/export /'
    echo "export STATS_RATE_PER_SEC=100000 STATS_RATE_BURST=100000 RESORT_RATE_PER_SEC=100000 RESORT_RATE_BURST=100000"
    echo "export CONCIERGE_NOTIFY=${CONCIERGE_NOTIFY:-on}"   # as deployed (ski-server/deploy/setenv.sh.example); off: poll the job table
    echo "export CATALINA_PID=\"$SKI_LOCAL/tomcat.pid\""
  } > "$TOMCAT_HOME/bin/setenv.sh")
  # no access log: one line per request filled 587 MB in an afternoon of load tests (and the disk with it)
  python3 - "$TOMCAT_HOME/conf/server.xml" << 'PY'
import re, sys
p = sys.argv[1]; s = open(p).read()
t = re.sub(r'<Valve className="org\.apache\.catalina\.valves\.AccessLogValve"[^>]*/>', '<!-- access log off (local_stack.sh) -->', s)
if t != s:
    open(p, "w").write(t)
PY
  rm -rf "$TOMCAT_HOME/webapps/ski-servlet"
  cp "$WAR" "$TOMCAT_HOME/webapps/ski-servlet.war"
  JAVA_HOME="$APP_JAVA_HOME" CATALINA_OUT="$SKI_LOCAL/logs/catalina.out" "$TOMCAT_HOME/bin/catalina.sh" start > /dev/null
  wait_for 90 "Tomcat (logs/catalina.out)" curl -sf -m 2 localhost:8080/ski-servlet/health
  say "server up: http://localhost:8080/ski-servlet"
}

stop_all() {
  if [ -x "$TOMCAT_HOME/bin/catalina.sh" ] && [ -f "$SKI_LOCAL/tomcat.pid" ]; then
    JAVA_HOME="$APP_JAVA_HOME" CATALINA_PID="$SKI_LOCAL/tomcat.pid" "$TOMCAT_HOME/bin/catalina.sh" stop 20 -force > /dev/null 2>&1
    rm -f "$SKI_LOCAL/tomcat.pid"
  fi
  if [ -f "$SKI_LOCAL/consumer.pid" ]; then kill "$(cat "$SKI_LOCAL/consumer.pid")" 2> /dev/null; rm -f "$SKI_LOCAL/consumer.pid"; fi
  docker stop "$RABBIT_NAME" > /dev/null 2>&1
  docker stop "$PG_CONTAINER" > /dev/null 2>&1
  LC_ALL=C "$PG_BIN/pg_ctl" -D "$PGDATA" stop -m fast > /dev/null 2>&1
  say "stopped (data kept in $SKI_LOCAL and the Docker volume skitrak-pg16-data)"
}

status() {
  local brew_state docker_state
  brew_state=$("$PG_BIN/pg_ctl" -D "$PGDATA" status > /dev/null 2>&1 && echo up || echo down)
  docker_state=$(docker container inspect -f '{{.State.Status}}' "$PG_CONTAINER" 2> /dev/null | tr -d '\n')
  printf "%-12s %s\n" PostgreSQL "Homebrew cluster $brew_state; Docker $PG_CONTAINER ${docker_state:-absent}"
  printf "%-12s %s\n" "app uses" "$(grep -h '^DB_URL=' "$SKI_LOCAL/consumer.env" 2> /dev/null | cut -d= -f2)"
  printf "%-12s %s\n" RabbitMQ "$(docker inspect -f '{{.State.Status}}' "$RABBIT_NAME" 2> /dev/null || echo 'down (or Docker not running)')"
  printf "%-12s %s\n" consumer "$(curl -s -m 2 localhost:8081/health > /dev/null && echo 'up :8081' || echo down)"
  printf "%-12s %s\n" server "$(curl -sf -m 2 -o /dev/null localhost:8080/ski-servlet/health && echo 'up :8080/ski-servlet' || echo down)"
}

case "${1:-}" in
  build) build ;;
  start)
    secrets; check_same_db
    if [ "$LOCAL_PG" = docker ]; then start_pg_docker; else start_pg; fi
    start_rabbit; start_consumer; start_tomcat ;;
  stop) stop_all ;;
  status) status ;;
  *) die "usage: bash local_stack.sh build|start|status|stop" ;;
esac
