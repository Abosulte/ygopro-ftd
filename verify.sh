#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
docker compose exec -T srvpro2 node <<'JS'
const assert = require('node:assert/strict');
const { DefaultHostInfoProvider } = require('./dist/src/room/default-hostinfo-provder');
const { calculateDuelOptions } = require('./dist/src/utility/calculate-duel-options');
const provider = new DefaultHostInfoProvider({config:{getString:()=>undefined}});
for (const [pass, rule, mode, ftd] of [
  ['111',5,0,false], ['FTD#111',5,0,true], ['FTD,M#111',5,1,true],
  ['T,FTD#123',5,2,true], ['MR1#111',1,0,false], ['M#FTD',5,1,false],
  ['NOTFTD#111',5,0,false], ['ftd，t#111',5,2,true],
]) {
  const h = provider.parseHostinfo(pass);
  assert.deepEqual([h.duel_rule,h.mode,!!(calculateDuelOptions(h)&512)], [rule,mode,ftd], pass);
  assert.equal(h.start_hand,5);
}
JS
build=$(sed -n 's/^BUILD_DIR=//p' .env)
cat "$build/angelus/test/client.mjs" verify-engine.mjs | docker compose exec -T angelus node --input-type=module
docker compose cp "$build/srvpro2/e2e/packet-reader.cjs" srvpro2:/tmp/ftd-packet-reader.cjs
docker compose exec -T srvpro2 node < verify-reconnect.cjs
