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
    local status=$1 deadline=$((SECONDS + 10))
    trap '' INT TERM
    kill -TERM "$server_pid" 2>/dev/null || true
    while kill -0 "$server_pid" 2>/dev/null; do
        if (( SECONDS >= deadline )); then
            echo 'srvpro 在 10 秒内未退出，正在强制停止。' >&2
            kill -KILL "$server_pid" 2>/dev/null || true
            local kill_deadline=$((SECONDS + 2))
            while kill -0 "$server_pid" 2>/dev/null; do
                if (( SECONDS >= kill_deadline )); then
                    echo 'srvpro 仍未退出，已保留运行链接，请检查该实例。' >&2
                    trap - EXIT
                    exit "$status"
                fi
                sleep 0.1
            done
            break
        fi
        sleep 0.1
    done
    wait "$server_pid" 2>/dev/null || true
    exit "$status"
}
trap clear_running EXIT
bash "$release/start.sh" &
server_pid=$!
trap 'stop 130' INT
trap 'stop 143' TERM
wait "$server_pid"
