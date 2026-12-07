'use strict';

const fs = require('node:fs');
const path = require('node:path');

// Read aliases only. This inventory does not imply a VM is active or reachable.
const defaultConfig = path.resolve(__dirname, '../../../ops/pool154/management-config');
const validTarget = /^team(?:[1-9]|10)$/;

function list() {
  if (process.env.CHALLENGE_VM_TARGETS !== undefined) {
    return [...new Set(process.env.CHALLENGE_VM_TARGETS.split(',').map(value => value.trim()).filter(value => validTarget.test(value)))].sort(numeric);
  }
  const file = process.env.CHALLENGE_VM_INVENTORY_FILE || defaultConfig;
  let source;
  try { source = fs.readFileSync(file, 'utf8'); }
  catch (err) {
    if (err.code === 'ENOENT') return [];
    throw err;
  }
  const targets = [];
  for (const line of source.split(/\r?\n/)) {
    const match = /^Host\s+(.+)$/i.exec(line);
    if (!match) continue;
    for (const alias of match[1].split(/\s+/)) if (validTarget.test(alias)) targets.push(alias);
  }
  return [...new Set(targets)].sort(numeric);
}

function numeric(a, b) { return Number(a.slice(4)) - Number(b.slice(4)); }

module.exports = { list };
