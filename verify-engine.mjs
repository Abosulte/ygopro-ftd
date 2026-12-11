import assert from 'node:assert/strict';
for (const [rule, tag, ftd, expected] of [
  [5,false,false,0], [5,false,true,1], [5,true,true,1], [1,false,false,1],
]) {
  const client = await connect('ws://127.0.0.1:' + (process.env.FTD_TEST_ANGELUS_PORT || 3001) + '/duel');
  try {
    const packet = startPacket(tag).setRegistry({ftd_first_turn_draw: ftd ? '1' : '0'});
    packet.duelRule = rule;
    packet.decks = packet.decks.map(() => Array(40).fill(89631139));
    assert(await client.call(packet) instanceof P.YGOProAngelusStartOk);
    let turn = false, main = false, draws = 0;
    for (let i = 0; i < 128 && !main; i++) {
      const result = await client.call(new P.YGOProAngelusProcess());
      assert(result instanceof P.YGOProAngelusProcessResult, result.message);
      const messages = result.decodeMessages();
      for (const msg of messages) {
        if (msg instanceof P.YGOProMsgNewTurn) turn = true;
        if (turn && msg instanceof P.YGOProMsgDraw) draws += msg.count;
        if (msg instanceof P.YGOProMsgNewPhase && msg.phase === 4) main = true;
      }
      if (!main && result.status === 1) {
        const prompt = messages.find(msg => msg instanceof P.YGOProMsgResponseBase);
        assert(prompt, 'Missing response prompt: ' + messages.map(m => m.constructor.name));
        const response = prompt.defaultResponse();
        assert(response, prompt.constructor.name);
        await client.call(new P.YGOProAngelusResponse().fromPartial({response}));
      }
      assert.notEqual(result.status, 2, 'Duel ended before main phase');
    }
    assert(main);
    assert.equal(draws, expected, JSON.stringify({rule,tag,ftd}));
  } finally {
    client.ws.terminate();
  }
}
console.log('普通、FTD、双打 FTD 和 MR1 的第一回合抽卡数均正确');
