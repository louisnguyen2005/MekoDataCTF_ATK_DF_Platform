#!/usr/bin/env node
// Bounded live checks for the Website, ForcAD and the local clamd upload gate.
// This script never reads or writes labs/full_rounds.
const fs = require('node:fs');
const path = require('node:path');
const net = require('node:net');
const os = require('node:os');
const crypto = require('node:crypto');

const ROOT = path.resolve(__dirname, '../..');
const SITE = path.join(ROOT, 'platform/MekoDataCTF_Website');
const args = process.argv.slice(2);
function option(name, fallback) {
  const index = args.indexOf(name);
  if (index < 0) return fallback;
  if (!args[index + 1] || args[index + 1].startsWith('--')) throw new Error(`${name} requires a value`);
  return args[index + 1];
}
function endpoint(value) {
  const url = new URL(value);
  if (!['http:', 'https:'].includes(url.protocol) || url.username || url.password || url.pathname !== '/' || url.search || url.hash) {
    throw new Error('HTTP target must be an origin without credentials or path');
  }
  return url.origin;
}
const groups = new Set(option('--only', 'network,http,malware').split(','));
if ([...groups].some(group => !['network', 'http', 'malware'].includes(group))) throw new Error('Invalid --only group');
const website = endpoint(option('--website', 'http://127.0.0.1:3000'));
const forcad = endpoint(option('--forcad', 'http://127.0.0.1:18080'));
const networkHost = option('--network-host', '127.0.0.1');
if (net.isIP(networkHost) === 0) throw new Error('--network-host must be an IP address');
const ports = option('--ports', '22,80,443,3000,18080,3310').split(',').map(Number);
if (!ports.length || ports.length > 32 || ports.some(port => !Number.isInteger(port) || port < 1 || port > 65535)) {
  throw new Error('--ports requires 1-32 valid TCP ports');
}
const closed = option('--expect-closed', '').split(',').filter(Boolean).map(Number);
if (closed.some(port => !ports.includes(port))) throw new Error('--expect-closed ports must appear in --ports');
const stamp = new Date().toISOString().replace(/[-:.]/g, '').replace('T', '-').replace('Z', 'Z');
const output = path.resolve(option('--output', path.join(ROOT, 'artifacts/security-validation', stamp)));
if (fs.existsSync(output)) throw new Error('Output directory already exists; choose a new --output to preserve earlier logs');
const results = [];
function add(group, name, status, evidence) { results.push({ group, name, status, evidence }); }

function checkPort(host, port) {
  return new Promise(resolve => {
    const socket = net.createConnection({ host, port });
    let done = false;
    const finish = state => { if (done) return; done = true; socket.destroy(); resolve(state); };
    socket.setTimeout(1500, () => finish('timeout'));
    socket.on('connect', () => finish('open'));
    socket.on('error', error => finish(error.code === 'ECONNREFUSED' ? 'closed' : error.code || 'error'));
  });
}

async function request(url, method = 'GET', body, headers = {}) {
  const started = Date.now();
  try {
    const response = await fetch(url, { method, body, headers, redirect: 'manual', signal: AbortSignal.timeout(8000) });
    await response.arrayBuffer();
    return { status: response.status, elapsed_ms: Date.now() - started,
      headers: { csp: response.headers.get('content-security-policy'), nosniff: response.headers.get('x-content-type-options'),
        retry_after: response.headers.get('retry-after') } };
  } catch (error) {
    return { error: error.name, elapsed_ms: Date.now() - started };
  }
}

async function main() {
  if (groups.has('network')) {
    for (const port of ports) {
      const state = await checkPort(networkHost, port);
      const status = closed.includes(port) ? (state === 'closed' || state === 'timeout' ? 'PASS' : 'FAIL') : 'OBSERVED';
      add('network', `tcp_${port}`, status, { host: networkHost, port, state });
    }
  }
  if (groups.has('http')) {
    const login = await request(`${website}/login`);
    add('http', 'website_headers', login.status === 200 && login.headers.csp && login.headers.nosniff === 'nosniff' ? 'PASS' : 'NOT_VERIFIED',
      { url: `${website}/login`, status: login.status || null, error: login.error || null,
        csp_present: Boolean(login.headers?.csp), nosniff: login.headers?.nosniff === 'nosniff' });
    const csrf = await request(`${website}/login`, 'POST', 'email=invalid%40example.test&password=invalid',
      { 'Content-Type': 'application/x-www-form-urlencoded' });
    add('http', 'website_csrf_reject', csrf.status === 403 ? 'PASS' : csrf.error ? 'NOT_VERIFIED' : 'FAIL',
      { url: `${website}/login`, ...csrf, headers: undefined });
    const submit = await request(`${website}/scoreboard/submit`, 'POST', '[]', { 'Content-Type': 'application/json' });
    add('http', 'website_submit_requires_team', submit.status === 401 ? 'PASS' : submit.error ? 'NOT_VERIFIED' : 'FAIL',
      { url: `${website}/scoreboard/submit`, ...submit, headers: undefined });
    const oversized = await request(`${website}/login`, 'POST', `a=${'x'.repeat(205 * 1024)}`,
      { 'Content-Type': 'application/x-www-form-urlencoded' });
    add('http', 'website_body_limit', oversized.status === 413 ? 'PASS' : oversized.error ? 'NOT_VERIFIED' : 'FAIL',
      { url: `${website}/login`, body_bytes: 2 + 205 * 1024, ...oversized, headers: undefined });
    const invalidToken = `audit-invalid-${crypto.randomUUID()}`;
    const verdicts = [];
    for (let i = 0; i < 4; i++) {
      const result = await request(`${forcad}/flags/`, 'PUT', '[]',
        { 'Content-Type': 'application/json', 'X-Team-Token': invalidToken });
      verdicts.push(result.status || result.error);
    }
    add('http', 'forcad_invalid_token_rate', verdicts.includes(429) ? 'PASS' : 'NOT_VERIFIED',
      { url: `${forcad}/flags/`, requests: 4, statuses: verdicts });
    const large = await request(`${forcad}/flags/`, 'PUT', ' '.repeat(11 * 1024),
      { 'Content-Type': 'application/json', 'X-Team-Token': `audit-invalid-${crypto.randomUUID()}` });
    add('http', 'forcad_body_limit', large.status === 413 ? 'PASS' : large.error ? 'NOT_VERIFIED' : 'FAIL',
      { url: `${forcad}/flags/`, body_bytes: 11 * 1024, status: large.status || null, error: large.error || null });
  }
  if (groups.has('malware')) {
    const { scan } = require(path.join(SITE, 'services/malwareScanner'));
    try {
      await scan(Buffer.from('MEKO_CLEAN_SCAN_SAMPLE'));
      add('malware', 'clamd_clean_sample', 'PASS', { verdict: 'clean' });
    } catch (error) {
      add('malware', 'clamd_clean_sample', 'NOT_VERIFIED', { error_code: error.code || 'error' });
    }
    // EICAR is a harmless standard AV test pattern; keep it out of source as a contiguous string.
    const eicar = Buffer.from('X5O!P%@AP[4' + String.fromCharCode(92) + 'PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*');
    try {
      await scan(eicar);
      add('malware', 'clamd_eicar_rejection', 'FAIL', { verdict: 'accepted' });
    } catch (error) {
      add('malware', 'clamd_eicar_rejection', error.code === 'malwareDetected' ? 'PASS' : 'NOT_VERIFIED',
        { error_code: error.code || 'error' });
    }
    const staged = path.join(os.tmpdir(), `meko-eicar-${crypto.randomUUID()}.txt`);
    try {
      fs.writeFileSync(staged, eicar, { flag: 'wx' });
      await scan(staged);
      add('malware', 'clamd_staged_file_rejection', 'FAIL', { verdict: 'accepted' });
    } catch (error) {
      add('malware', 'clamd_staged_file_rejection', error.code === 'malwareDetected' ? 'PASS' : 'NOT_VERIFIED',
        { error_code: error.code || 'error' });
    } finally { fs.rmSync(staged, { force: true }); }
  }
  fs.mkdirSync(output, { recursive: true });
  const summary = [`Security validation — ${new Date().toISOString()}`, `Output: ${output}`, '',
    ...results.map(item => `[${item.status}] ${item.group}/${item.name}: ${JSON.stringify(item.evidence)}`), '',
    'PASS is limited to this target and run. OBSERVED is a port observation, not proof of attack blocking.',
    'NOT_VERIFIED means the service/condition was unavailable or the result was inconclusive.',
    'No real malware, credentials, team tokens, flags or unbounded traffic were used.', ''];
  fs.writeFileSync(path.join(output, 'results.json'), JSON.stringify({ started_at: new Date().toISOString(), results }, null, 2));
  fs.writeFileSync(path.join(output, 'summary.txt'), summary.join('\n'));
  const hashes = ['results.json', 'summary.txt'].map(name => `${crypto.createHash('sha256').update(fs.readFileSync(path.join(output, name))).digest('hex')}  ${name}`);
  fs.writeFileSync(path.join(output, 'SHA256SUMS.txt'), `${hashes.join('\n')}\n`);
  console.log(output);
  console.log(summary.slice(3, -4).join('\n'));
  if (results.some(item => item.status === 'FAIL')) process.exitCode = 1;
}
main().catch(error => { console.error(error.message); process.exitCode = 2; });
