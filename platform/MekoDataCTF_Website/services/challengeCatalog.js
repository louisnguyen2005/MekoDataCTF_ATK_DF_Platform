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
  selected_version TEXT, state TEXT NOT NULL DEFAULT 'draft', archived_at TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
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
CREATE TABLE IF NOT EXISTS catalog_vm_results (
  event_id INTEGER NOT NULL REFERENCES catalog_events(id),
  challenge_id TEXT NOT NULL REFERENCES catalog_challenges(id),
  target TEXT NOT NULL, status TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '',
  PRIMARY KEY (event_id, target)
);
`);
// Existing installations may already have the first catalog schema.
const columns = new Set(db.prepare('PRAGMA table_info(catalog_challenges)').all().map(row => row.name));
if (!columns.has('selected_version')) db.exec('ALTER TABLE catalog_challenges ADD COLUMN selected_version TEXT');
if (!columns.has('state')) {
  db.exec("ALTER TABLE catalog_challenges ADD COLUMN state TEXT NOT NULL DEFAULT 'draft'");
  db.exec("UPDATE catalog_challenges SET state='archived' WHERE archived_at IS NOT NULL");
}

function validate(manifest) {
  if (!manifest || manifest.schema_version !== 1 || !idPattern.test(manifest.id || '') ||
      !versionPattern.test(manifest.version || '') || !idPattern.test(manifest.service_id || '') ||
      !categories.has(manifest.category) || typeof manifest.name !== 'string' ||
      !manifest.name.trim() || manifest.name.length > 160) throw new Error('Invalid catalog manifest');
  const serialized = JSON.stringify(manifest);
  if (Buffer.byteLength(serialized) > 65536) throw new Error('Manifest too large');
  return serialized;
}

function recordEvent(id, action, actor, detail, targets) {
  const eventId = db.prepare('INSERT INTO catalog_events(challenge_id,action,actor,detail) VALUES (?,?,?,?)').run(id, action, actor, JSON.stringify(detail)).lastInsertRowid;
  const insert = db.prepare('INSERT INTO catalog_vm_results(event_id,challenge_id,target,status,detail) VALUES (?,?,?,?,?)');
  const unique = [...new Set(targets || [])];
  if (unique.length > 10 || unique.some(target => !/^team(?:[1-9]|10)$/.test(target))) throw new Error('Invalid VM target snapshot');
  for (const target of unique) insert.run(eventId, id, target, 'not_attempted', 'local_catalog_only');
}

function addVersion(manifest, packageBytes, actor, targets = []) {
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
    recordEvent(manifest.id, 'version_added', actor, {version: manifest.version, digest}, targets);
  }).immediate();
  return { id: manifest.id, version: manifest.version, digest };
}

function archive(id, actor, targets = []) {
  if (!idPattern.test(id || '') || typeof actor !== 'string' || !actor.trim()) throw new Error('Invalid request');
  return db.transaction(() => {
    const row = db.prepare('SELECT archived_at,selected_version,state FROM catalog_challenges WHERE id=?').get(id);
    if (!row) throw new Error('Challenge not found');
    if (row.archived_at) return false;
    if (row.state === 'active') throw new Error('Deactivate on VMs before archiving an active challenge');
    db.prepare("UPDATE catalog_challenges SET archived_at=?,state='archived' WHERE id=?").run(new Date().toISOString(), id);
    recordEvent(id, 'archived', actor, { version: row.selected_version }, targets);
    return true;
  }).immediate();
}

function restore(id, version, actor, targets = []) {
  if (!idPattern.test(id || '') || !versionPattern.test(version || '') || typeof actor !== 'string' || !actor.trim()) throw new Error('Invalid request');
  // Read and verify the immutable package before changing catalog state.
  const selected = getVersion(id, version);
  if (!selected) throw new Error('Version not found');
  db.transaction(() => {
    const row = db.prepare('SELECT archived_at FROM catalog_challenges WHERE id=?').get(id);
    if (!row) throw new Error('Challenge not found');
    if (!row.archived_at) throw new Error('Archive challenge before restore');
    db.prepare("UPDATE catalog_challenges SET archived_at=NULL,selected_version=?,state='draft' WHERE id=?").run(version, id);
    recordEvent(id, 'restored', actor, { version, digest: selected.digest }, targets);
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
  validate, addVersion, getVersion,
  archive, restore,
  selected: id => {
    const row = db.prepare('SELECT selected_version FROM catalog_challenges WHERE id=? AND archived_at IS NULL').get(id);
    return row?.selected_version ? getVersion(id, row.selected_version) : null;
  },
  list: (includeArchived = false) => db.prepare(`SELECT * FROM catalog_challenges ${includeArchived ? '' : 'WHERE archived_at IS NULL'} ORDER BY category,name,id`).all(),
  versions: id => db.prepare('SELECT challenge_id,version,digest,manifest,created_at FROM catalog_versions WHERE challenge_id=? ORDER BY created_at,version').all(id),
  events: id => db.prepare('SELECT * FROM catalog_events WHERE challenge_id=? ORDER BY id').all(id),
  vmResults: id => db.prepare(`SELECT r.event_id,r.target,r.status,r.detail,e.action,e.actor,e.created_at,
    CASE WHEN json_valid(e.detail) THEN json_extract(e.detail,'$.version') ELSE NULL END AS version
    FROM catalog_vm_results r JOIN catalog_events e ON e.id=r.event_id
    WHERE r.challenge_id=? ORDER BY r.event_id DESC, CAST(substr(r.target,5) AS INTEGER)`).all(id),
  find: id => db.prepare('SELECT * FROM catalog_challenges WHERE id=?').get(id),
  allVersions: () => db.prepare('SELECT DISTINCT version FROM catalog_versions ORDER BY version').all().map(row => row.version),
  search: ({ q = '', service = '', status = '', version = '' } = {}) => {
    const clauses = [];
    const args = [];
    if (q) { clauses.push('(instr(lower(c.id), lower(?)) > 0 OR instr(lower(c.name), lower(?)) > 0 OR instr(lower(c.service_id), lower(?)) > 0)'); args.push(q, q, q); }
    if (service) { clauses.push('c.category=?'); args.push(service); }
    if (status) { clauses.push('c.state=?'); args.push(status); }
    if (version) { clauses.push('EXISTS (SELECT 1 FROM catalog_versions v2 WHERE v2.challenge_id=c.id AND v2.version=?)'); args.push(version); }
    const where = clauses.length ? `WHERE ${clauses.join(' AND ')}` : '';
    return db.prepare(`SELECT c.*, COUNT(v.version) AS version_count
      FROM catalog_challenges c LEFT JOIN catalog_versions v ON v.challenge_id=c.id
      ${where} GROUP BY c.id ORDER BY c.category,c.name,c.id`).all(...args);
  },
};
