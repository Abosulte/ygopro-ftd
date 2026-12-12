#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
exec 9>.native/run.lock
flock -n 9 || { echo '本目录已有服务在运行' >&2; exit 1; }
exec 8>.native/state.lock
flock 8
release=$(realpath -e .native/current)
ln -s "$release" "$release/running-$$"
mv -Tf "$release/running-$$" .native/running
exec 8>&-
clear_running() {
    # The run lock stays held until this process exits.
    if [[ .native/running -ef $release ]]; then rm -f -- .native/running; fi
}
stop() {
    local status=$1
    kill -TERM "$server_pid" 2>/dev/null || true
    wait "$server_pid" || true
    exit "$status"
}
trap clear_running EXIT
bash "$release/start.sh" &
server_pid=$!
trap 'stop 130' INT
trap 'stop 143' TERM
wait "$server_pid"
