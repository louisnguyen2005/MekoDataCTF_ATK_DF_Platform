'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const temporary = fs.mkdtempSync(path.join(os.tmpdir(), 'meko-import-'));
process.env.DB_FILE = path.join(temporary, 'site.sqlite');
process.env.CHALLENGE_STORE_DIR = path.join(temporary, 'packages');
const catalog = require('../services/challengeCatalog');
const packages = require('../services/challengePackage');
const importer = require('../services/challengeImport');

const manifest = {
  schema_version: 1, id: 'web.import-sample', version: '1.0.0', name: 'Import sample',
  category: 'web', service_id: 'web', package_format: 'meko-challenge-package-v1',
  configuration: 'config/deployment.json', checker: { available: true, entrypoint: 'checker/checker.py' },
};
function make(overrides = {}, fileOverrides = {}) {
  const current = { ...manifest, ...overrides };
  return packages.encode(current, {
    'manifest.json': Buffer.from(JSON.stringify(current)),
    'config/deployment.json': Buffer.from(JSON.stringify({ challenge_id: current.id, service_id: current.service_id })),
    'service/app.py': Buffer.from('print("ready")\n'),
    'checker/checker.py': Buffer.from('print("check")\n'),
    'checker/status.json': Buffer.from(JSON.stringify(current.checker)),
    ...fileOverrides,
  });
}

test('validates and imports a selected version as draft', () => {
  const bytes = make();
  assert.equal(importer.inspect(bytes).checkerReady, true);
  assert.throws(() => importer.importDraft(bytes, '2.0.0', 'admin'), /Phiên bản/);
  assert.equal(catalog.find(manifest.id), undefined);
  importer.importDraft(bytes, '1.0.0', 'admin');
  assert.equal(catalog.find(manifest.id).state, 'draft');
  assert.throws(() => importer.importDraft(bytes, '1.0.0', 'admin'), /tồn tại/);
  assert.equal(catalog.versions(manifest.id).length, 1);
});

test('rejects inconsistent or incomplete packages before storage', () => {
  assert.throws(() => importer.inspect(make({}, { 'manifest.json': Buffer.from('{}') })), /không khớp/);
  assert.throws(() => importer.inspect(make({}, { 'checker/checker.py': undefined })), /Invalid package file/);
  const noSource = packages.encode(manifest, {
    'manifest.json': Buffer.from(JSON.stringify(manifest)),
    'config/deployment.json': Buffer.from(JSON.stringify({ challenge_id: manifest.id, service_id: manifest.service_id })),
    'checker/checker.py': Buffer.from('ok'),
  });
  assert.throws(() => importer.inspect(noSource), /mã nguồn/);
});

test('archive and restore keep history and block active challenge deletion', () => {
  const db = require('../config/database');
  db.prepare("UPDATE catalog_challenges SET state='active' WHERE id=?").run(manifest.id);
  assert.throws(() => catalog.archive(manifest.id, 'admin'), /Deactivate/);
  db.prepare("UPDATE catalog_challenges SET state='draft' WHERE id=?").run(manifest.id);
  catalog.archive(manifest.id, 'admin');
  assert.equal(catalog.find(manifest.id).state, 'archived');
  assert.throws(() => importer.importDraft(make({ version: '2.0.0' }), '2.0.0', 'admin'), /Khôi phục/);
  catalog.restore(manifest.id, '1.0.0', 'admin');
  assert.equal(catalog.find(manifest.id).state, 'draft');
  assert.deepEqual(catalog.events(manifest.id).map(row => row.action), ['version_added', 'archived', 'restored']);
});

test.after(() => fs.rmSync(temporary, { recursive: true, force: true }));
