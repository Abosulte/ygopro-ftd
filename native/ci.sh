#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
bash deploy-source.sh
bash native/run.sh > .native/test.log 2>&1 &
pid=$!
cleanup() { kill "$pid" 2>/dev/null || true; wait "$pid" || true; tail -n 80 .native/test.log; }
trap cleanup EXIT
for ((i=0; i<120; i++)); do
  kill -0 "$pid"
  if [[ -f .native/ports ]]; then
    source .native/ports
    if (echo > "/dev/tcp/127.0.0.1/$GAME_PORT") 2>/dev/null; then break; fi
  fi
  sleep 1
done
bash native/verify.sh
