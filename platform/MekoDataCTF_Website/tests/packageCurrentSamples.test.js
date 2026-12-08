'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const crypto = require('node:crypto');
const temporaryCatalog = fs.mkdtempSync(path.join(os.tmpdir(), 'meko-sample-catalog-'));
process.env.DB_FILE = path.join(temporaryCatalog, 'catalog.sqlite');
process.env.CHALLENGE_STORE_DIR = path.join(temporaryCatalog, 'packages');
const packages = require('../services/challengePackage');
const { samples, build } = require('../scripts/package-current-samples');
const catalog = require('../services/challengeCatalog');
const importer = require('../services/challengeImport');

test('Web and Crypto sample packages retain service data paths and checker bytes', () => {
  assert.equal(samples.length, 2);
  for (const item of samples) {
    const { manifest, bytes, digest } = build(item);
    const decoded = packages.decode(bytes);
    assert.equal(decoded.manifest.id, item.id);
    assert.equal(decoded.manifest.version, '1.0.0');
    assert.deepEqual(decoded.manifest.migration.preserve_data, item.data);
    assert.equal(crypto.createHash('sha256').update(bytes).digest('hex'), digest);
    const original = fs.readFileSync(path.resolve(__dirname, '../../../labs/challenge_library', item.source, 'checker.py'));
    assert.deepEqual(decoded.files['checker/checker.py'], original);
    assert.deepEqual(decoded.files['service/checker.py'], original);
    assert.ok(decoded.files['service/service.py']);
    assert.equal(JSON.parse(decoded.files['config/deployment.json']).challenge_id, item.id);
  }
});

test('sample package builder writes only to the requested directory', () => {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), 'meko-samples-'));
  try {
    const { main } = require('../scripts/package-current-samples');
    const original = process.stdout.write;
    process.stdout.write = () => true;
    try { main(['--output', folder]); } finally { process.stdout.write = original; }
    assert.deepEqual(fs.readdirSync(folder).sort(), samples.map(item => `${item.id}-1.0.0.meko.gz`).sort());
  } finally {
    fs.rmSync(folder, { recursive: true, force: true });
  }
});

test('new sample versions preserve legacy catalog history and selected version', () => {
  for (const item of samples) {
    const next = build(item);
    const oldManifest = { ...next.manifest, version: '0.1.0' };
    const oldFiles = packages.decode(next.bytes).files;
    oldFiles['manifest.json'] = Buffer.from(JSON.stringify(oldManifest));
    const oldBytes = packages.encode(oldManifest, oldFiles);
    importer.importDraft(oldBytes, '0.1.0', 'migration-test');
    importer.importDraft(next.bytes, '1.0.0', 'migration-test');
    assert.deepEqual(catalog.versions(item.id).map(row => row.version), ['0.1.0', '1.0.0']);
    assert.equal(catalog.find(item.id).selected_version, '0.1.0');
    assert.deepEqual(catalog.getVersion(item.id, '0.1.0').bytes, oldBytes);
    assert.deepEqual(catalog.getVersion(item.id, '1.0.0').bytes, next.bytes);
  }
});

test.after(() => fs.rmSync(temporaryCatalog, { recursive: true, force: true }));
