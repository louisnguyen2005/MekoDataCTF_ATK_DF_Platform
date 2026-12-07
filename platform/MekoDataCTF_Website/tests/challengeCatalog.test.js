'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const crypto = require('node:crypto');

const temporary = fs.mkdtempSync(path.join(os.tmpdir(), 'meko-catalog-'));
process.env.DB_FILE = path.join(temporary, 'site.sqlite');
process.env.CHALLENGE_STORE_DIR = path.join(temporary, 'packages');
const catalog = require('../services/challengeCatalog');
const challengePackage = require('../services/challengePackage');

test('versioned package survives archive and exact-version restore', () => {
  const base = { schema_version: 1, id: 'web.storage-sample', name: 'Storage sample', category: 'web', service_id: 'web' };
  const first = { ...base, version: '1.0.0' };
  const second = { ...base, version: '2.0.0' };
  const files = {
    'config/deployment.json': Buffer.from('{"mode":"one"}'),
    'checker/main.py': Buffer.from('print("checker one")\n'),
  };
  const originalBytes = challengePackage.encode(first, files);
  const stored = catalog.addVersion(first, originalBytes, 'test');
  assert.equal(stored.digest, crypto.createHash('sha256').update(originalBytes).digest('hex'));
  assert.equal(catalog.selected(first.id).version, '1.0.0');
  assert.throws(() => catalog.addVersion(first, originalBytes, 'test'));

  const secondBytes = challengePackage.encode(second, {
    ...files,
    'config/deployment.json': Buffer.from('{"mode":"two"}'),
    'checker/main.py': Buffer.from('print("checker two")\n'),
  });
  catalog.addVersion(second, secondBytes, 'test');
  assert.equal(catalog.selected(first.id).version, '1.0.0');

  assert.equal(catalog.archive(first.id, 'test'), true);
  assert.equal(catalog.list().length, 0);
  assert.equal(catalog.getVersion(first.id, '1.0.0').digest, stored.digest);
  const restored = catalog.restore(first.id, '2.0.0', 'test');
  const extracted = challengePackage.decode(restored.bytes);
  assert.equal(extracted.files['config/deployment.json'].toString(), '{"mode":"two"}');
  assert.equal(extracted.files['checker/main.py'].toString(), 'print("checker two")\n');
  assert.equal(catalog.selected(first.id).version, '2.0.0');

  catalog.archive(first.id, 'test');
  assert.equal(catalog.restore(first.id, '1.0.0', 'test').digest, stored.digest);
  assert.deepEqual(catalog.getVersion(first.id, '1.0.0').bytes, originalBytes);
  assert.deepEqual(catalog.events(first.id).map(row => row.action), [
    'version_added', 'version_added', 'archived', 'restored', 'archived', 'restored',
  ]);
});

test('catalog filters service, name, status and available version', () => {
  const db = require('../config/database');
  assert.equal(catalog.search({ service: 'web' }).length, 1);
  assert.equal(catalog.search({ q: 'STORAGE' }).length, 1);
  assert.equal(catalog.search({ version: '2.0.0' }).length, 1);
  assert.equal(catalog.search({ version: '3.0.0' }).length, 0);
  db.prepare("UPDATE catalog_challenges SET state='active' WHERE id=?").run('web.storage-sample');
  assert.equal(catalog.search({ status: 'active' }).length, 1);
  assert.throws(() => catalog.archive('web.storage-sample', 'test'), /Deactivate/);
  db.prepare("UPDATE catalog_challenges SET state='draft' WHERE id=?").run('web.storage-sample');
  catalog.archive('web.storage-sample', 'test');
  assert.equal(catalog.search({ status: 'archived' }).length, 1);
  catalog.restore('web.storage-sample', '1.0.0', 'test');
  assert.equal(catalog.search({ status: 'draft' }).length, 1);
});

test('damaged package cannot be read or restored', () => {
  const item = catalog.getVersion('web.storage-sample', '1.0.0');
  const filename = path.join(process.env.CHALLENGE_STORE_DIR, item.digest);
  const original = fs.readFileSync(filename);
  try {
    fs.writeFileSync(filename, 'tampered');
    assert.throws(() => catalog.getVersion('web.storage-sample', '1.0.0'), /integrity/);
    catalog.archive('web.storage-sample', 'test');
    assert.throws(() => catalog.restore('web.storage-sample', '1.0.0', 'test'), /integrity/);
    assert.equal(catalog.list().length, 0);
  } finally {
    fs.writeFileSync(filename, original);
    fs.rmSync(temporary, { recursive: true, force: true });
  }
});
