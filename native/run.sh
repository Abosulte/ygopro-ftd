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
exec bash "$release/start.sh"
