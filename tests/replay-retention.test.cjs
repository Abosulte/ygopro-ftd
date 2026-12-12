'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const {test} = require('node:test');
const {prune} = require('../native/replay-retention.cjs');

test('limits affect standalone replays only', async () => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'ftd-replay-'));
  const now = Date.now();
  const day = 86400000;
  try {
    const owned = n => `ftd-local-2026-12-12 12-00-00 123-${n} A VS B.yrp`;
    for (const [name, age] of [[owned(1), 0], [owned(2), 1], [owned(3), 31],
      ['old-replay.yrp', 50], ['ftd-local-other.yrp', 50]]) {
      const file = path.join(dir, name);
      await fs.writeFile(file, 'replay');
      await fs.utimes(file, (now-age*day)/1000, (now-age*day)/1000);
    }
    await prune(dir, {max_days: 30, max_files: 0}, now);
    assert.deepEqual((await fs.readdir(dir)).sort(),
      [owned(1), owned(2), 'ftd-local-other.yrp', 'old-replay.yrp'].sort());
    await prune(dir, {max_days: 0, max_files: 1}, now);
    assert.deepEqual((await fs.readdir(dir)).sort(),
      [owned(1), 'ftd-local-other.yrp', 'old-replay.yrp'].sort());
  } finally {
    await fs.rm(dir, {recursive: true, force: true});
  }
});
