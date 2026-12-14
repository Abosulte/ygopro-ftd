#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
export PATH="$PWD/bin:$PATH"
cd srvpro
if [[ ! -x ygopro/check-core ]]; then
    echo '当前构建未包含 check-core，无法执行完整验收。请用 BUILD_TESTING=ON 重新构建。' >&2
    exit 1
fi
if [[ ${AUDIT_CARDS:-0} == 1 ]]; then
    (cd ygopro && ./check-core)
fi
../bin/node rooms.cjs
