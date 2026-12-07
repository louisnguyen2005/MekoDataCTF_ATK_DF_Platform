'use strict';

// Imports local source candidates as immutable draft packages. No VM deployment.
const fs = require('node:fs');
const path = require('node:path');
const catalog = require('../services/challengeCatalog');
const packages = require('../services/challengePackage');

const library = path.resolve(__dirname, '../../../labs/challenge_library');
const source = JSON.parse(fs.readFileSync(path.join(library, 'catalog.json'), 'utf8'));
if (source.schema_version !== 1 || !Array.isArray(source.new_challenges)) throw new Error('Invalid library index');

const variantNumbers = {
  'pwn.signed-debit': 1, 'pwn.heap-note-overflow': 2, 'pwn.off-by-one-packet': 3,
  'pwn.relative-read-vault': 4, 'pwn.union-badge': 5,
  'rev.rotate.falcon': 1, 'rev.hash.astra': 2, 'rev.permutation.orbit': 3,
  'rev.vm.comet': 4, 'rev.arithmetic.nebula': 5,
};

function importOne(item) {
  const directory = path.resolve(library, item.package);
  if (!directory.startsWith(library + path.sep) || !fs.statSync(directory).isDirectory()) throw new Error(`Invalid package: ${item.id}`);
  const version = '0.1.0';
  if (catalog.versions(item.id).some(row => row.version === version)) return false;
  const checkerAvailable = fs.existsSync(path.join(directory, 'checker.py'));
  const configuration = {
    challenge_id: item.id, service_id: item.service, status: 'draft',
    runtime: item.service === 'blockchain' ? 'foundry' : 'container',
    variant: variantNumbers[item.id] || null,
  };
  const manifest = {
    schema_version: 1, id: item.id, version, name: item.id,
    category: item.service, service_id: item.service,
    difficulty: item.difficulty, source_status: item.status,
    checker: { available: checkerAvailable, entrypoint: checkerAvailable ? 'checker/checker.py' : null },
    configuration: 'config/deployment.json', package_format: 'meko-challenge-package-v1',
  };
  const files = packages.sourceFiles(directory);
  files['config/deployment.json'] = Buffer.from(JSON.stringify(configuration));
  files['checker/status.json'] = Buffer.from(JSON.stringify(manifest.checker));
  if (checkerAvailable) files['checker/checker.py'] = fs.readFileSync(path.join(directory, 'checker.py'));
  files['manifest.json'] = Buffer.from(JSON.stringify(manifest));
  catalog.addVersion(manifest, packages.encode(manifest, files), 'library-import');
  return true;
}

let added = 0;
for (const item of source.new_challenges) if (importOne(item)) added++;
process.stdout.write(JSON.stringify({ total: source.new_challenges.length, added, existing: source.new_challenges.length - added }) + '\n');
