#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
if [[ ! -f .native/run.lock ]]; then
    echo '原生服务未运行，请先启动 bash native/run.sh。' >&2
    exit 1
fi
exec 9<.native/run.lock
if flock -n 9 || [[ ! -e .native/running/check.sh ]]; then
    echo '原生服务未运行，请先启动 bash native/run.sh。' >&2
    exit 1
fi
exec 9<&-
exec bash .native/running/check.sh
