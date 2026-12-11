#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
docker compose exec -T srvpro2 node < verify-rooms.cjs
build=$(sed -n 's/^BUILD_DIR=//p' .env)
cat "$build/angelus/test/client.mjs" verify-engine.mjs | docker compose exec -T angelus node --input-type=module
docker compose cp "$build/srvpro2/e2e/packet-reader.cjs" srvpro2:/tmp/ftd-packet-reader.cjs
docker compose exec -T srvpro2 node < verify-reconnect.cjs
