#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
docker compose --env-file .state/mycard.env exec -T -e EXACT_ROOMS="${EXACT_ROOMS:-}" -e AUDIT_CARDS="${AUDIT_CARDS:-0}" srvpro bash check.sh
