#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
export PATH="$PWD/bin:$PATH"
cd srvpro
(cd ygopro && ./check-core)
node rooms.cjs
