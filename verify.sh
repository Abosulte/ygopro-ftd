#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
docker compose --env-file .state/mycard.env exec -T -e EXACT_ROOMS="${EXACT_ROOMS:-}" srvpro bash check.sh
