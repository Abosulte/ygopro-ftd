'use strict';
const fs = require('node:fs/promises');
const path = require('node:path');

const owned = /^ftd-local-\d{4}-\d{2}-\d{2} \d{2}-\d{2}-\d{2} \d+-\d+ .*\.yrp$/;
async function ignoreMissing(operation, fallback) {
  try {
    return await operation;
  } catch (error) {
    if (error.code !== 'ENOENT') throw error;
    return fallback;
  }
}

async function prune(directory, policy, now = Date.now()) {
  if (!policy) return;
  const {max_days: days, max_files: count} = policy;
  if (![days, count].every(n => Number.isSafeInteger(n) && n >= 0))
    throw new Error('local_replay_retention limits must be nonnegative integers');
  if (!days && !count) return;
  const files = [];
  const entries = await ignoreMissing(fs.readdir(directory, {withFileTypes: true}), []);
  for (const entry of entries) {
    if (!entry.isFile() || !owned.test(entry.name)) continue;
    const name = path.join(directory, entry.name);
    const stat = await ignoreMissing(fs.lstat(name));
    if (stat?.isFile()) files.push({name, modified: stat.mtimeMs});
  }
  files.sort((a, b) => b.modified - a.modified || a.name.localeCompare(b.name));
  for (const [index, file] of files.entries()) {
    if ((count && index >= count) || (days && now - file.modified > days * 86400000))
      await ignoreMissing(fs.unlink(file.name));
  }
}
module.exports = {prune};
