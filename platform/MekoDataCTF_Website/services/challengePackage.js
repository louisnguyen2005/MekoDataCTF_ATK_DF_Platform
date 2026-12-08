'use strict';

const fs = require('node:fs');
const path = require('node:path');
const zlib = require('node:zlib');

const MAX_FILE = 20 * 1024 * 1024;
const MAX_PACKAGE = 50 * 1024 * 1024;

function validName(name) {
  return typeof name === 'string' && name.length > 0 && name.length < 256 &&
    !name.startsWith('/') && !name.includes('\\') &&
    name.split('/').every(part => part && part !== '.' && part !== '..');
}

function encode(manifest, files) {
  if (!manifest || typeof manifest !== 'object' || !files || typeof files !== 'object') throw new Error('Invalid challenge package');
  const entries = [];
  let total = 0;
  for (const name of Object.keys(files).sort()) {
    if (!validName(name) || !Buffer.isBuffer(files[name])) throw new Error('Invalid package file');
    total += files[name].length;
    if (files[name].length > MAX_FILE || total > MAX_PACKAGE) throw new Error('Package too large');
    entries.push([name, files[name].toString('base64')]);
  }
  const data = zlib.gzipSync(Buffer.from(JSON.stringify({ format: 'meko-challenge-package-v1', manifest, entries })), { mtime: 0 });
  if (data.length > MAX_PACKAGE) throw new Error('Package too large');
  return data;
}

function decode(bytes) {
  if (!Buffer.isBuffer(bytes) || !bytes.length || bytes.length > MAX_PACKAGE) throw new Error('Invalid package');
  const unpacked = zlib.gunzipSync(bytes, { maxOutputLength: MAX_PACKAGE * 2 });
  const bundle = JSON.parse(unpacked.toString('utf8'));
  if (bundle.format !== 'meko-challenge-package-v1' || !Array.isArray(bundle.entries)) throw new Error('Unknown package format');
  const files = {};
  let total = 0;
  if (bundle.entries.length > 4096) throw new Error('Too many package entries');
  for (const entry of bundle.entries) {
    if (!Array.isArray(entry) || entry.length !== 2) throw new Error('Invalid package entry');
    const [name, encoded] = entry;
    if (!validName(name) || typeof encoded !== 'string' || Object.hasOwn(files, name)) throw new Error('Invalid package entry');
    const value = Buffer.from(encoded, 'base64');
    if (value.toString('base64') !== encoded) throw new Error('Invalid package encoding');
    total += value.length;
    if (value.length > MAX_FILE || total > MAX_PACKAGE) throw new Error('Package too large');
    files[name] = value;
  }
  return { manifest: bundle.manifest, files };
}

function sourceFiles(directory) {
  const out = {};
  function walk(current, prefix) {
    for (const item of fs.readdirSync(current, { withFileTypes: true })) {
      if (item.name === '__pycache__' || item.name === '.git') continue;
      const name = prefix ? `${prefix}/${item.name}` : item.name;
      if (!validName(name) || item.isSymbolicLink()) throw new Error('Unsafe package path');
      if (item.isDirectory()) walk(path.join(current, item.name), name);
      else if (item.isFile()) out[`service/${name}`] = fs.readFileSync(path.join(current, item.name));
      else throw new Error('Unsupported package entry');
    }
  }
  walk(directory, '');
  return out;
}

module.exports = { encode, decode, sourceFiles };
