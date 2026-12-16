// Run in the installed srvpro directory, with its locked protocol packages.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const net = require('node:net');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
const {setTimeout: delay} = require('node:timers/promises');
const P = require('ygopro-msg-encode');
const Deck = require('ygopro-deck-encode').default;
const config = require('./config/config.json');
const admin = require('./config/admin_user.json').users.admin;
const nonce = require('node:crypto').randomBytes(3).toString('hex');
const version = Number(fs.readFileSync('ygopro/gframe/config.h', 'utf8').match(/PRO_VERSION = (0x[\da-f]+)/i)[1]);
let port = config.port;

// Use a single real TCP egress for all test clients, including reconnects.
// Only opt in on a disposable server, never send invalid requests during live verification.
async function throughProxy() {
  const proxy = net.createServer(client => {
    const upstream = net.connect(config.port, '127.0.0.1');
    client.pipe(upstream).pipe(client);
    for (const [a,b] of [[client,upstream],[upstream,client]]) {
      a.on('error', () => b.destroy());
      a.on('close', () => b.destroy());
    }
  });
  await new Promise((resolve,reject) => {
    proxy.once('error',reject);
    proxy.listen(0, '127.0.0.1', resolve);
  });
  port = proxy.address().port;
  try {
    for (let i=0; i<7; i++) {
      await new Promise((resolve,reject) => {
        const bad = net.connect(port,'127.0.0.1', () => bad.write(Buffer.of(3,0,0x16,0,0)));
        bad.setTimeout(3000, () => bad.destroy(Error('pre-connect CHAT was not closed')));
        bad.on('data', () => reject(Error('pre-connect CHAT received data')));
        bad.on('error',reject);
        bad.on('close',resolve);
      });
    }
    await main();
  } finally {
    proxy.close();
  }
}
const trace = (...args) => { if (process.env.TRACE) console.log(...args); };

// Forty distinct OCG normal monsters. Keep deck and banlist checks enabled.
const cards = [
  32864,549481,1184620,1761063,1784619,2118022,2311603,2468169,2483611,2863439,
  3170832,2964201,3134241,3573512,3797883,4035199,4042268,4179849,4920010,5053103,
  5265750,5388481,5434080,5464695,6297941,7359741,7562372,7892180,8471389,8508055,
  8715625,5628232,9159938,10262698,5818798,10538007,11813953,11987744,12143771,12482652
];
function fixtureDeck(code = cards[0]) {
  return Deck.fromYdkString('#main\n' + [code,...cards.slice(1)].join('\n') + '\n#extra\n!side\n');
}

async function listRooms() {
  const query = new URLSearchParams({username: 'admin', pass: admin.password});
  const res = await fetch('http://127.0.0.1:' + config.modules.http.port + '/api/getrooms?' + query,
                          {signal: AbortSignal.timeout(5000)});
  assert(res.ok);
  return (await res.json()).rooms;
}

let serial = 0;
function startRoom(spec) {
  const index = ++serial;
  const {pass, mode = 0, rule = 5, ftd = false, reconnect, watch, draw = 1, ns = false} = spec;
  const seats = mode === 2 ? 4 : 2;
  const games = mode === 1 ? 2 : 1;
  const expected = ftd || rule < 3 ? draw : 0;
  const options = (rule << 16) | (mode === 2 ? 0x20 : 0) | (ns ? 0x10 : 0);
  const sockets = new Set(), ready = new Set();
  let replays, rejected = false;
  const lobby = Promise.withResolvers(), finished = Promise.withResolvers();
  const name = seat => 'v' + nonce + index + 'p' + seat;
  let host, firstPrompt, restored = false, spectator = false, rounds = 0;
  let voter, confirmed = false, observerReplay, observerEnded = false;
  // srvpro skips confirmation for local bots. Use a second loopback address
  // for the voting team on direct runs. The proxy run has one shared address.
  const vote = spec.lateWatch && port === config.port;
  function finishIfReady() {
    if (replays && (!spec.lateWatch || observerEnded)) finished.resolve();
  }
  let timeout = setTimeout(() => fail(Error('timeout ' + pass + ' ready=' + [...ready] +
    ' rounds=' + rounds)), 45000);
  function fail(e) {
    lobby.reject(e);
    finished.reject(e);
  }
  finished.promise.catch(() => {}); // May fail while another lobby is still opening.
  function close() {
    clearTimeout(timeout);
    for (const s of sockets) s.destroy();
  }
  function connect(seat, back = false) {
    const observer = seat === seats;
    const localAddress = vote && !observer && seat >= 2 ? '127.0.0.2' : undefined;
    const s = net.connect({port, host:'127.0.0.1', localAddress});
    sockets.add(s);
    const send = packet => s.write(packet.toFullPayload());
    const update = (code = spec.allow) => send(new P.YGOProCtosUpdateDeck().fromPartial({deck: fixtureDeck(code)}));
    const respond = response => {
      assert(response, 'missing response in ' + pass);
      send(new P.YGOProCtosResponse().fromPartial({response}));
    };
    if (!seat && !back) host = send;
    s.on('error', fail);
    s.on('connect', () => {
      const info = new P.YGOProCtosPlayerInfo().fromPartial({name: name(seat)}).toFullPayload();
      const join = new P.YGOProCtosJoinGame().fromPartial({version, pass}).toFullPayload();
      if (port !== config.port) {
        const handshake = Buffer.concat([Buffer.of(5,0,0x17,0,0,0,0), info, join]);
        s.write(handshake.subarray(0,1));
        setTimeout(() => { if (!s.destroyed) s.write(handshake.subarray(1)); }, 25);
      } else {
        s.write(info);
        s.write(join);
      }
    });
    let pending = Buffer.alloc(0), turn = 0, opening, draws, main, zonesBlocked, wins = 0;
    const received = [];
    function checkFinished() {
      if (wins === games && received.length === games && !replays) {
        replays = received;
        finishIfReady();
      }
    }
    s.on('data', chunk => {
      pending = Buffer.concat([pending, chunk]);
      try {
        while (pending.length >= 3) {
          const n = pending.readUInt16LE() + 2;
          assert(n >= 3);
          if (pending.length < n) break;
          const frame = pending.subarray(0, n);
          pending = pending.subarray(n);
          handle(frame);
        }
      } catch (e) { fail(e); }
    });
    function handle(frame) {
      const type = frame[2];
      const is = cls => type === cls.identifier;
      const parse = cls => new cls().fromFullPayload(frame);
      trace(pass, seat, back, type, frame.subarray(3, 12).toString('hex'));
      if (is(P.YGOProStocErrorMsg)) {
        const error = parse(P.YGOProStocErrorMsg);
        assert(!seat && spec.ban && !rejected, pass + ' rejected ' + frame.toString('hex'));
        // ERRMSG_DECKERROR / DECKERROR_LFLIST, never unknown-card or OCG-only.
        assert.deepEqual([error.msg, error.code], [2, 0x10000000 | spec.ban], pass);
        console.log(pass, 'rejected by banlist', spec.ban);
        rejected = true;
        return update();
      }
      if (is(P.YGOProStocJoinGame)) {
        const h = parse(P.YGOProStocJoinGame).info;
        assert.deepEqual([h.mode,h.duel_rule,h.start_hand,h.draw_count,!!h.no_check_deck],
                         [mode,rule,5,draw,false], pass);
        if (!spec.bot) assert(h.lflist, 'missing banlist');
        if (observer) return lobby.resolve();
        update(!seat && !back && spec.ban ? spec.ban : spec.allow);
        if (!spec.bot && !back && seat + 1 < seats) connect(seat + 1);
      }
      if (!seat && !back && is(P.YGOProStocHsPlayerChange)) {
        const change = parse(P.YGOProStocHsPlayerChange);
        if (change.playerState === P.PlayerChangeState.READY && ready.size < seats) {
          ready.add(change.playerPosition);
          if (ready.size === seats) watch ? connect(seats) : lobby.resolve();
        }
      }
      if (spec.lateWatch && is(P.YGOProStocTeammateSurrender)) {
        assert(!observer && (seat === voter.seat || seat === (voter.seat ^ 1)));
        if (seat !== voter.seat) {
          assert(!confirmed);
          confirmed = true;
          send(new P.YGOProCtosSurrender());
        }
        return;
      }
      if (observer && spec.lateWatch && is(P.YGOProStocReplay)) {
        assert.equal(wins, 1, 'missing spectator MSG_WIN before replay');
        assert(!observerReplay);
        observerReplay = Buffer.from(frame.subarray(3));
        return;
      }
      if (observer && spec.lateWatch && is(P.YGOProStocDuelEnd)) {
        assert(observerReplay && !observerEnded, 'expected replay before spectator DUEL_END');
        observerEnded = true;
        return finishIfReady();
      }
      if (is(P.YGOProStocSelectHand))
        send(new P.YGOProCtosHandResult().fromPartial({res: seat ? P.HandResult.SCISSORS : P.HandResult.ROCK}));
      if (is(P.YGOProStocSelectTp))
        send(new P.YGOProCtosTpResult().fromPartial({res: seat ? P.TurnPlayerResult.SECOND : P.TurnPlayerResult.FIRST}));
      if (!observer && is(P.YGOProStocTimeLimit)) {
        const player = parse(P.YGOProStocTimeLimit).player;
        const active = mode === 2 ? (player ? (turn === 1 ? 3 : 2) : 0) : player;
        if (seat === active) send(new P.YGOProCtosTimeConfirm());
      }
      if (!observer && is(P.YGOProStocChangeSide)) update();
      if (!observer && is(P.YGOProStocReplay)) {
        received.push(Buffer.from(frame.subarray(3)));
        checkFinished();
      }
      if (!is(P.YGOProStocGameMsg)) return;
      // MSG_FIELD_DISABLED. Both shared Extra Monster Zones must be blocked.
      if (frame[3] === 56 && (frame.readUInt32LE(4) & 0x600060) === 0x600060)
        zonesBlocked = true;
      const msg = parse(P.YGOProStocGameMsg).msg;
      if (observer) {
        if (msg instanceof P.YGOProMsgStart) spectator = !!msg.observerFlag;
        if (spec.lateWatch && msg instanceof P.YGOProMsgNewTurn && ++turn === 2)
          voter.send(new P.YGOProCtosSurrender());
        if (spec.lateWatch && msg instanceof P.YGOProMsgWin) {
          assert.deepEqual([msg.player, msg.type], [0, 0]);
          ++wins;
        }
        return;
      }
      if (msg instanceof P.YGOProMsgStart) {
        assert.equal(msg.duelRule, rule);
        turn = 0;
        opening = [0,0];
        draws = [0,0];
        main = false;
        zonesBlocked = false;
      }
      if (back && msg instanceof P.YGOProMsgReloadField) {
        assert.deepEqual(msg.players.map(p => p.handCount), [5 + expected, 5]);
        restored = true;
        turn = 1;
      }
      if (msg instanceof P.YGOProMsgNewTurn) {
        ++turn;
        if (turn === 1) assert.equal(msg.player, 0);
      }
      if (msg instanceof P.YGOProMsgDraw && !back) {
        if (!turn) opening[msg.player] += msg.count;
        if (turn === 1 && !main) draws[msg.player] += msg.count;
      }
      if (msg instanceof P.YGOProMsgNewPhase && msg.phase === 4 && turn === 1 && !back) {
        main = true;
        assert(zonesBlocked, pass + " is missing the disabled Extra Monster Zones");
        assert.deepEqual(opening, [5,5], pass);
        assert.deepEqual(draws, [expected,0], pass);
        if (!seat) ++rounds;
      }
      if (msg instanceof P.YGOProMsgSelectIdleCmd) {
        if (turn === 2) {
          if (spec.deckOut) return respond(msg.prepareResponse(P.IdleCmdType.TO_EP));
          if (spec.lateWatch) {
            voter = {seat, send};
            return connect(seats);
          }
          return send(new P.YGOProCtosSurrender());
        }
        assert.equal(turn, 1);
        assert.equal(seat, 0);
        if (back) {
          assert(restored);
          assert.deepEqual(frame, firstPrompt);
        } else {
          assert(main);
          if (reconnect) {
            firstPrompt = Buffer.from(frame);
            s.destroy();
            setTimeout(() => connect(seat, true), 400);
            return;
          }
        }
        return respond(msg.prepareResponse(P.IdleCmdType.TO_EP));
      }
      if (spec.deckOut && msg instanceof P.YGOProMsgSelectCard)
        return respond(msg.prepareResponse(Array.from({length:msg.min}, (_,index) => ({index}))));
      if (msg instanceof P.YGOProMsgResponseBase) return respond(msg.defaultResponse());
      if (msg instanceof P.YGOProMsgWin) {
        if (spec.deckOut) assert.deepEqual([msg.player, msg.type], [1, 2]);
        ++wins;
        checkFinished();
      }
    }
  }
  connect(0);
  return {pass, mode, lobby: lobby.promise, close, start: () => host(new P.YGOProCtosHsStart()),
    async verify() {
      await finished.promise;
      assert.equal(rounds, games, pass);
      if (spec.ban) assert(rejected, 'banlist not enforced in ' + pass);
      if (watch || spec.lateWatch) assert(spectator, 'observer did not see game start');
      if (spec.lateWatch) {
        if (vote) assert(confirmed, 'missing teammate confirmation');
        assert.deepEqual(observerReplay, replays[0], 'spectator vs player replay');
      }
      if (reconnect) assert(restored);
      const dir = config.modules.tournament_mode?.replay_path || './replays';
      let files;
      for (let i = 0; i < 60; ++i) {
        files = fs.readdirSync(dir).filter(f => f.includes(name(0)) && f.endsWith('.yrp')).sort();
        if (files.length === games && files.every(f => fs.statSync(path.join(dir,f)).size)) break;
        await delay(100);
      }
      assert.equal(files.length, games, 'persisted YRP count ' + pass);
      const seeds = new Set();
      for (const [i, file] of files.entries()) {
        const seed = replays[i].subarray(32,64);
        assert.equal(seed.length, 32);
        assert.equal(seed[20], 1);
        assert.equal(seed[21], ftd ? 3 : 2, pass);
        const hash = require('node:crypto').createHash('sha256')
          .update('Abosulte/ygopro-408/room-rules').update(seed.subarray(0,22)).digest();
        assert.deepEqual(seed.subarray(22), hash.subarray(0,10));
        seeds.add(seed.toString('hex'));
        assert.equal(seeds.size, i + 1, 'reused match seed');
        const target = path.resolve(dir, file);
        assert.deepEqual(fs.readFileSync(target), replays[i], 'STOC_REPLAY vs persisted YRP');
        execFileSync(path.resolve('ygopro/check-core'), [target, String(options), String(expected), String(draw)],
                     {cwd: 'ygopro', stdio: 'inherit', timeout: 15000});
      }
      const status = [pass, 'games', games, 'draws', expected];
      if (reconnect) status.push('reconnected');
      if (watch) status.push('observed');
      if (spec.lateWatch) status.push(confirmed ? 'team vote' : 'surrender', 'late observer WIN, REPLAY, DUEL_END');
      console.log(...status);
    }};
}

async function run(specs) {
  const rooms = specs.map(startRoom);
  try {
    await Promise.all(rooms.map(r => r.lobby));
    const live = await listRooms();
    for (const room of rooms) {
      assert(live.some(r => r.roomname === room.pass && r.roommode === room.mode), room.pass);
      room.start();
    }
    await Promise.all(rooms.map(r => r.verify()));
  } finally {
    rooms.forEach(r => r.close());
  }
}

async function verifyBot() {
  const room = startRoom({pass:'AI#Chaos408', bot:true});
  try {
    await room.lobby;
    console.log('WindBot Chaos408 joined and readied its deck');
  } finally {
    room.close();
  }
}

async function main() {
  const id = process.env.EXACT_ROOMS ? '111' : nonce;
  const tagId = process.env.EXACT_ROOMS ? '123' : nonce;
  await run([
    {pass: id, reconnect:true, watch:true, ban:6631034},
    {pass:'FTD#'+id, ftd:true, reconnect:true, ban:2511},
    {pass:'FTD,M#'+id, mode:1, ftd:true},
    {pass:'T,FTD#'+tagId, mode:2, ftd:true},
    {pass:'MR1#'+id, rule:1}
  ]);
  await run([
    {pass:'ftd，t#'+id, mode:2, ftd:true},
    {pass:'NOTFTD#'+id},
    {pass:process.env.EXACT_ROOMS ? 'FTD' : id+',FTD'},
    {pass:process.env.EXACT_ROOMS ? 'M#FTD' : 'M#'+id+',FTD', mode:1},
    {pass:'FTD,NS#'+id, ftd:true, ns:true},
    {pass:'FTD,DR0#'+id, ftd:true, draw:0},
    {pass:'FTD,DR35#'+id, ftd:true, draw:35, deckOut:true}
  ]);
  await run([
    {pass:'T#'+(process.env.EXACT_ROOMS ? '1111' : id), mode:2, lateWatch:true},
    {pass:'LF2#'+id, ban:2906250},
    {pass:'LF3,FTD#'+id, ftd:true, allow:6631034},
    {pass:'LF4#'+id, allow:6631034, ban:20292186}
  ]);
  if (config.modules.windbot.enabled) await verifyBot();
}
(process.env.VERIFY_STREAM === "1" ? throughProxy() : main()).catch(e => { console.error(e); process.exit(1); });
