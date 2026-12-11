#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
root=$PWD
build=$(realpath -e .native/current)
[[ $EUID != 0 ]] || { echo "PostgreSQL 需要普通账户" >&2; exit 1; }
umask 077
exec 9>.native/run.lock
flock -n 9 || { echo "本实例已启动" >&2; exit 1; }
export PATH="$build/node/bin:$(pg_config --bindir):$PATH"
db="$root/.native/postgres"
if [[ ! -d $db ]]; then
  stage=$(mktemp -d "$root/.native/initdb-XXXXXXXX")
  initdb -D "$stage" --encoding=UTF8 --no-locale --auth-local=peer --auth-host=reject
  mv -T "$stage" "$db"
fi
socket_dir=$(mktemp -d)
pids=()
cleanup() {
  trap - EXIT INT TERM
  if (( ${#pids[@]} )); then
    kill "${pids[@]}" 2>/dev/null || true
    wait || true
  fi
  rmdir "$socket_dir" 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 0' INT TERM
python3 native/ports.py > .native/ports.next
mv -f .native/ports.next .native/ports
source .native/ports
cat .native/ports
postgres -D "$db" -k "$socket_dir" -c listen_addresses= -p 5432 &
pids+=($!)
for ((i=0; i<60; i++)); do
  pg_isready -q -h "$socket_dir" -p 5432 && break
  kill -0 "${pids[0]}" && sleep 1 || exit 1
done
pg_isready -q -h "$socket_dir" -p 5432
(
  cd "$build/angelus"
  export host=127.0.0.1 port="$ANGELUS_PORT" YGOPRO_PATH="$build/ygopro"
  export OCGCORE_WASM_PATH="$build/core/build/bin/wasm_esm/Release/libocgcore.wasm"
  exec node dist/main.js
) &
pids+=($!)
(
  cd "$build/windbot"
  exec mono WindBot.exe ServerMode=true "ServerPort=$WINDBOT_PORT"
) &
pids+=($!)
curl -fsS --retry 60 --retry-delay 1 --retry-connrefused "http://127.0.0.1:$ANGELUS_PORT/readyz"
(
  cd "$build/srvpro2"
  export PORT="$GAME_PORT" WS_PORT API_PORT
  if [[ -n ${API_BIND:-} ]]; then export API_HOST="$API_BIND"; fi
  export ANGELUS_ENDPOINT="http://127.0.0.1:$ANGELUS_PORT" WINDBOT_ENDPOINT="ws://127.0.0.1:$WINDBOT_PORT"
  export DB_HOST="$socket_dir" DB_PORT=5432 DB_NAME=postgres DB_USER="$(id -un)"
  export ENABLE_RECONNECT=1 ENABLE_WINDBOT=1 ENABLE_MENU=1
  exec node dist/index.js
) &
pids+=($!)
wait -n
# Any child exiting ends this instance. systemd restarts the service on failure.
exit 1
