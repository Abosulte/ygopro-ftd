#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
umask 077
mkdir -p .state
exec 9>.state/deploy.lock
flock -n 9 || { echo "另一个部署正在运行" >&2; exit 1; }
docker compose version >/dev/null
source upstream.lock
build=$(mktemp -d .state/build-XXXXXXXX)
source prepare.sh
python3 ports.py "$build" > .env.next
cat upstream.lock >> .env.next
# Retain an explicit bind address across redeployments unless overridden.
previous_bind=
if [[ -f .env ]]; then previous_bind=$(sed -n 's/^API_BIND=//p' .env); fi
printf 'API_BIND=%s\n' "${API_BIND:-${previous_bind:-127.0.0.1}}" >> .env.next
docker compose --env-file .env.next build
docker compose --env-file .env.next up -d --wait
mv .env.next .env
ln -s "$build/expansions" "$build/link"
mv -Tf "$build/link" expansions
git -C "$build/ttt" rev-parse HEAD
grep -E '^(GAME_PORT|WS_PORT|API_PORT|API_BIND)=' .env
