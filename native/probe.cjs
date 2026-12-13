// A short room probe does not need admin credentials or generate a replay.
const net = require('node:net');
const {port} = require('./config/config.json');
const P = require('ygopro-msg-encode');
const version = Number(require('node:fs').readFileSync(__dirname + '/ygopro/gframe/config.h', 'utf8')
  .match(/PRO_VERSION = (0x[\da-f]+)/i)[1]);
const id = 'verify' + require('node:crypto').randomBytes(5).toString('hex');
const client = net.connect(port, '127.0.0.1', () => {
  const info = new P.YGOProCtosPlayerInfo().fromPartial({name:id}).toFullPayload();
  client.write(info.subarray(0, 1));
  setTimeout(() => client.write(Buffer.concat([info.subarray(1),
    new P.YGOProCtosJoinGame().fromPartial({version,pass:id}).toFullPayload()])), 30);
});
const timer = setTimeout(() => process.exit(1), 10000);
let pending = Buffer.alloc(0), joined = false;
client.on('data', chunk => {
  pending = Buffer.concat([pending, chunk]);
  while (pending.length >= 3) {
    const size = pending.readUInt16LE() + 2;
    if (pending.length < size) break;
    if (pending[2] === P.YGOProStocErrorMsg.identifier || size < 3) process.exit(1);
    if (pending[2] === P.YGOProStocJoinGame.identifier) {
      joined = true;
      clearTimeout(timer);
      client.destroy();
      return;
    }
    pending = pending.subarray(size);
  }
});
client.on('close', () => { if (!joined) process.exit(1); });
