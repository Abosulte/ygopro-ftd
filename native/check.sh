#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
export PATH="$PWD/bin:$PATH"
cd srvpro
if [[ ${AUDIT_CARDS:-0} == 1 ]]; then
    (cd ygopro && ./check-core)
fi
node rooms.cjs
