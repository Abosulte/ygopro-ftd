#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
root=$PWD
build=$(realpath -e .native/current)
source .native/ports
export PATH="$build/node/bin:$PATH"
( cd "$build/srvpro2" && node < "$root/verify-rooms.cjs" )
( cd "$build/angelus" && cat test/client.mjs "$root/verify-engine.mjs" | FTD_TEST_ANGELUS_PORT="$ANGELUS_PORT" node --input-type=module )
( cd "$build/srvpro2" && FTD_TEST_GAME_PORT="$GAME_PORT" FTD_PACKET_READER="$build/srvpro2/e2e/packet-reader.cjs" node < "$root/verify-reconnect.cjs" )
