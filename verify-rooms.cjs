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
