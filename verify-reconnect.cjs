const assert = require('node:assert/strict');
const net = require('node:net');
const P = require('ygopro-msg-encode');
const Deck = require('ygopro-deck-encode').default;
const { PacketReader } = require(process.env.FTD_PACKET_READER || '/tmp/ftd-packet-reader.cjs');

async function play(ftd) {
  const id = Math.random().toString(36).slice(2, 8);
  const pass = (ftd ? 'FTD,NC#' : 'NC#') + id;
  const deck = Deck.fromYdkString('#main\n' + '89631139\n'.repeat(40) + '#extra\n!side\n');
  const sockets = new Set();
  let secondJoined = false, started = false, restored = false;
  let originalChoice, active;
  const timeout = setTimeout(() => { throw Error('Timed out in ' + pass); }, 45000);
  try {
    await new Promise((resolve, reject) => {
      function join(seat, reconnecting = false) {
        const conn = net.connect(Number(process.env.FTD_TEST_GAME_PORT || 7911), '127.0.0.1');
        sockets.add(conn);
        const send = packet => conn.write(packet.toFullPayload());
        conn.on('error', reject);
        conn.on('connect', () => {
          send(new P.YGOProCtosPlayerInfo().fromPartial({name: 'check' + seat + id}));
          send(new P.YGOProCtosJoinGame().fromPartial({version: 0x1362, pass}));
        });
        const reader = new PacketReader(frame => {
          const type = frame[2];
          if (type === P.YGOProStocErrorMsg.identifier) throw Error('Server rejected ' + pass);
          if (type === P.YGOProStocJoinGame.identifier) {
            send(new P.YGOProCtosUpdateDeck().fromPartial({deck}));
            if (!secondJoined) { secondJoined = true; join(1); }
          }
          if (seat === 0 && !started && type === P.YGOProStocHsPlayerChange.identifier) {
            const state = new P.YGOProStocHsPlayerChange().fromFullPayload(frame);
            if (state.playerPosition === 1 && state.playerState === P.PlayerChangeState.READY) {
              started = true;
              send(new P.YGOProCtosHsStart());
            }
          }
          if (type === P.YGOProStocSelectHand.identifier)
            send(new P.YGOProCtosHandResult().fromPartial({res: seat ? P.HandResult.PAPER : P.HandResult.ROCK}));
          if (type === P.YGOProStocSelectTp.identifier)
            send(new P.YGOProCtosTpResult().fromPartial({res: P.TurnPlayerResult.FIRST}));
          if (type !== P.YGOProStocGameMsg.identifier) return;
          const msg = new P.YGOProStocGameMsg().fromFullPayload(frame).msg;
          if (reconnecting && msg instanceof P.YGOProMsgReloadField) {
            assert.deepEqual(msg.players.map(p => p.handCount).sort(), [5, ftd ? 6 : 5]);
            restored = true;
          }
          if (msg instanceof P.YGOProMsgSelectIdleCmd) {
            if (!originalChoice) {
              originalChoice = Buffer.from(msg.toPayload());
              active = seat;
              conn.destroy();
              setTimeout(() => join(seat, true), 350);
            } else if (reconnecting) {
              assert(restored);
              assert.equal(seat, active);
              assert.deepEqual(Buffer.from(msg.toPayload()), originalChoice);
              send(new P.YGOProCtosSurrender());
            }
          }
          if (!originalChoice && msg instanceof P.YGOProMsgResponseBase) {
            const response = msg.defaultResponse();
            assert(response, msg.constructor.name);
            send(new P.YGOProCtosResponse().fromPartial({response}));
          }
          if (reconnecting && msg instanceof P.YGOProMsgWin) resolve();
        });
        conn.on('data', data => {
          try { reader.receive(data); } catch (e) { reject(e); }
        });
      }
      join(0);
    });
    console.log('Verified TCP duel, reconnect, hand counts and resumed choice:', pass);
  } finally {
    clearTimeout(timeout);
    for (const conn of sockets) conn.destroy();
  }
}
play(false).then(() => play(true)).catch(e => { console.error(e); process.exit(1); });
