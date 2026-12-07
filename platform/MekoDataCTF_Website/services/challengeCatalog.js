'use strict';

// Local catalog and immutable package storage. This module does not deploy code.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const db = require('../config/database');

const root = path.resolve(process.env.CHALLENGE_STORE_DIR || path.join(__dirname, '..', 'data', 'challenge-store'));
const categories = new Set(['web', 'crypto', 'pwn', 'rev', 'blockchain']);
const idPattern = /^[a-z0-9]+(?:[._-][a-z0-9]+)*$/;
const versionPattern = /^[0-9]+\.[0-9]+\.[0-9]+(?:-[a-zA-Z0-9.-]+)?$/;

db.exec(`
CREATE TABLE IF NOT EXISTS catalog_challenges (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, category TEXT NOT NULL, service_id TEXT NOT NULL,
  selected_version TEXT, archived_at TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS catalog_versions (
  challenge_id TEXT NOT NULL REFERENCES catalog_challenges(id), version TEXT NOT NULL,
  digest TEXT NOT NULL, manifest TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (challenge_id, version)
);
CREATE TABLE IF NOT EXISTS catalog_events (
  id INTEGER PRIMARY KEY, challenge_id TEXT NOT NULL REFERENCES catalog_challenges(id),
  action TEXT NOT NULL, actor TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
`);
// Existing installations may already have the first catalog schema.
const columns = new Set(db.prepare('PRAGMA table_info(catalog_challenges)').all().map(row => row.name));
if (!columns.has('selected_version')) db.exec('ALTER TABLE catalog_challenges ADD COLUMN selected_version TEXT');

function validate(manifest) {
  if (!manifest || manifest.schema_version !== 1 || !idPattern.test(manifest.id || '') ||
      !versionPattern.test(manifest.version || '') || !idPattern.test(manifest.service_id || '') ||
      !categories.has(manifest.category) || typeof manifest.name !== 'string' ||
      !manifest.name.trim() || manifest.name.length > 160) throw new Error('Invalid catalog manifest');
  const serialized = JSON.stringify(manifest);
  if (Buffer.byteLength(serialized) > 65536) throw new Error('Manifest too large');
  return serialized;
}

function addVersion(manifest, packageBytes, actor) {
  const serialized = validate(manifest);
  if (!Buffer.isBuffer(packageBytes) || !packageBytes.length || packageBytes.length > 50 * 1024 * 1024) throw new Error('Invalid package');
  if (typeof actor !== 'string' || !actor.trim()) throw new Error('Actor required');
  const digest = crypto.createHash('sha256').update(packageBytes).digest('hex');
  fs.mkdirSync(root, { recursive: true, mode: 0o700 });
  const filename = path.join(root, digest);
  try { fs.writeFileSync(filename, packageBytes, { flag: 'wx', mode: 0o600 }); }
  catch (err) {
    if (err.code !== 'EEXIST') throw err;
    const stat = fs.lstatSync(filename);
    if (!stat.isFile() || crypto.createHash('sha256').update(fs.readFileSync(filename)).digest('hex') !== digest) {
      throw new Error('Existing package integrity check failed');
    }
  }
  // Hash-addressed files are never deleted on transaction failure; an orphan can be
  // garbage-collected after a separate reference audit, without racing another writer.
  db.transaction(() => {
    const existing = db.prepare('SELECT * FROM catalog_challenges WHERE id=?').get(manifest.id);
    if (existing && (existing.category !== manifest.category || existing.service_id !== manifest.service_id)) throw new Error('Challenge identity conflict');
    if (existing?.archived_at) throw new Error('Restore challenge before adding a version');
    if (!existing) db.prepare('INSERT INTO catalog_challenges(id,name,category,service_id,selected_version) VALUES (?,?,?,?,?)').run(manifest.id, manifest.name, manifest.category, manifest.service_id, manifest.version);
    db.prepare('INSERT INTO catalog_versions(challenge_id,version,digest,manifest) VALUES (?,?,?,?)').run(manifest.id, manifest.version, digest, serialized);
    db.prepare('INSERT INTO catalog_events(challenge_id,action,actor,detail) VALUES (?,?,?,?)').run(manifest.id, 'version_added', actor, JSON.stringify({version: manifest.version, digest}));
  }).immediate();
  return { id: manifest.id, version: manifest.version, digest };
}

function archive(id, actor) {
  if (!idPattern.test(id || '') || typeof actor !== 'string' || !actor.trim()) throw new Error('Invalid request');
  return db.transaction(() => {
    const row = db.prepare('SELECT archived_at,selected_version FROM catalog_challenges WHERE id=?').get(id);
    if (!row) throw new Error('Challenge not found');
    if (row.archived_at) return false;
    db.prepare('UPDATE catalog_challenges SET archived_at=? WHERE id=?').run(new Date().toISOString(), id);
    db.prepare('INSERT INTO catalog_events(challenge_id,action,actor,detail) VALUES (?,?,?,?)').run(id, 'archived', actor, JSON.stringify({ version: row.selected_version }));
    return true;
  }).immediate();
}

function restore(id, version, actor) {
  if (!idPattern.test(id || '') || !versionPattern.test(version || '') || typeof actor !== 'string' || !actor.trim()) throw new Error('Invalid request');
  // Read and verify the immutable package before changing catalog state.
  const selected = getVersion(id, version);
  if (!selected) throw new Error('Version not found');
  db.transaction(() => {
    const row = db.prepare('SELECT archived_at FROM catalog_challenges WHERE id=?').get(id);
    if (!row) throw new Error('Challenge not found');
    if (!row.archived_at) throw new Error('Archive challenge before restore');
    db.prepare('UPDATE catalog_challenges SET archived_at=NULL,selected_version=? WHERE id=?').run(version, id);
    db.prepare('INSERT INTO catalog_events(challenge_id,action,actor,detail) VALUES (?,?,?,?)').run(id, 'restored', actor, JSON.stringify({ version, digest: selected.digest }));
  }).immediate();
  return selected;
}

function getVersion(id, version) {
  const row = db.prepare('SELECT * FROM catalog_versions WHERE challenge_id=? AND version=?').get(id, version);
  if (!row) return null;
  const bytes = fs.readFileSync(path.join(root, row.digest));
  if (crypto.createHash('sha256').update(bytes).digest('hex') !== row.digest) throw new Error('Package integrity check failed');
  return { ...row, manifest: JSON.parse(row.manifest), bytes };
}

module.exports = {
  addVersion, getVersion,
  archive, restore,
  selected: id => {
    const row = db.prepare('SELECT selected_version FROM catalog_challenges WHERE id=? AND archived_at IS NULL').get(id);
    return row?.selected_version ? getVersion(id, row.selected_version) : null;
  },
  list: (includeArchived = false) => db.prepare(`SELECT * FROM catalog_challenges ${includeArchived ? '' : 'WHERE archived_at IS NULL'} ORDER BY category,name,id`).all(),
  versions: id => db.prepare('SELECT challenge_id,version,digest,manifest,created_at FROM catalog_versions WHERE challenge_id=? ORDER BY created_at,version').all(id),
  events: id => db.prepare('SELECT * FROM catalog_events WHERE challenge_id=? ORDER BY id').all(id),
};
