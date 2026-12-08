'use strict';

// Build two existing gallery challenges as immutable v1 packages. No catalog or VM mutation.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const packages = require('../services/challengePackage');

const repo = path.resolve(__dirname, '../../..');
const samples = [
  { id: 'web.ssti.vault', category: 'web', source: 'web_extended', port: 8080,
    data: ['CHALLENGE_DB', 'ACTIVE_FLAG_FILE'] },
  { id: 'crypto.rsa.broadcast', category: 'crypto', source: 'crypto_suite', port: 8091,
    data: ['CHALLENGE_DB', 'CRYPTO_MATERIAL'] },
];

function build(item) {
  const directory = path.join(repo, 'labs/challenge_library', item.source);
  const files = packages.sourceFiles(directory);
  const checker = fs.readFileSync(path.join(directory, 'checker.py'));
  const version = '1.0.0';
  const manifest = {
    schema_version: 1, id: item.id, version, name: item.id, category: item.category,
    service_id: item.category, package_format: 'meko-challenge-package-v1',
    configuration: 'config/deployment.json',
    checker: { available: true, entrypoint: 'checker/checker.py' },
    migration: { from_version: '0.1.0', preserve_data: item.data,
      checker_sha256: crypto.createHash('sha256').update(checker).digest('hex') },
  };
  files['checker/checker.py'] = checker;
  files['checker/status.json'] = Buffer.from(JSON.stringify(manifest.checker));
  files['config/deployment.json'] = Buffer.from(JSON.stringify({
    challenge_id: item.id, service_id: item.category, runtime: 'container',
    port: item.port, preserve_data: item.data, status: 'draft',
  }));
  files['manifest.json'] = Buffer.from(JSON.stringify(manifest));
  const bytes = packages.encode(manifest, files);
  return { manifest, bytes, digest: crypto.createHash('sha256').update(bytes).digest('hex') };
}

function main(args = process.argv.slice(2)) {
  if (args.length !== 2 || args[0] !== '--output') throw new Error('Usage: node package-current-samples.js --output DIR');
  const output = path.resolve(args[1]);
  fs.mkdirSync(output, { recursive: true, mode: 0o700 });
  const result = [];
  for (const item of samples) {
    const artifact = build(item);
    const file = path.join(output, `${item.id}-1.0.0.meko.gz`);
    fs.writeFileSync(file, artifact.bytes, { mode: 0o600 });
    result.push({ id: item.id, version: '1.0.0', digest: artifact.digest, file });
  }
  process.stdout.write(JSON.stringify(result) + '\n');
}

if (require.main === module) main();
module.exports = { samples, build, main };
