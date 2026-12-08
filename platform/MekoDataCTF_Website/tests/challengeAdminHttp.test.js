'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const temporary = fs.mkdtempSync(path.join(os.tmpdir(), 'meko-admin-challenge-'));
process.env.DB_FILE = path.join(temporary, 'site.sqlite');
process.env.CHALLENGE_STORE_DIR = path.join(temporary, 'packages');
process.env.CHALLENGE_VM_TARGETS = 'team3,team1,team2,team2';
process.env.SESSION_SECRET = 'challenge-admin-http-test-secret';
const User = require('../models/User');
const catalog = require('../services/challengeCatalog');
const packages = require('../services/challengePackage');
const app = require('../app');

function token(html) {
  const match = html.match(/name="_csrf" value="([^"]+)"/);
  assert.ok(match, 'CSRF token is rendered');
  return match[1];
}

test('admin HTTP flow validates upload, archives and restores with CSRF', async () => {
  User.create({ email: 'operator@example.test', password: 'test-secret-123', role: 'admin', fullName: 'Operator' });
  const server = app.listen(0, '127.0.0.1');
  await new Promise(resolve => server.once('listening', resolve));
  const base = `http://127.0.0.1:${server.address().port}`;
  let cookie = '';
  async function request(route, options = {}) {
    const response = await fetch(base + route, { redirect: 'manual', ...options, headers: { ...(cookie ? { cookie } : {}), ...(options.headers || {}) } });
    const setCookie = response.headers.get('set-cookie');
    if (setCookie) cookie = setCookie.split(';')[0];
    return response;
  }
  try {
    let response = await request('/admin/challenges/import');
    assert.equal(response.status, 302);
    response = await request('/login');
    const loginToken = token(await response.text());
    response = await request('/login', { method: 'POST', body: new URLSearchParams({ _csrf: loginToken, email: 'operator@example.test', password: 'test-secret-123' }) });
    assert.equal(response.status, 302);
    response = await request('/admin/challenges/import');
    assert.equal(response.status, 200);
    const csrf = token(await response.text());
    const manifest = { schema_version: 1, id: 'web.http-import', name: 'HTTP import', version: '1.0.0', category: 'web', service_id: 'web', package_format: 'meko-challenge-package-v1', configuration: 'config/deployment.json', checker: { available: false, entrypoint: null } };
    const bytes = packages.encode(manifest, {
      'manifest.json': Buffer.from(JSON.stringify(manifest)),
      'config/deployment.json': Buffer.from(JSON.stringify({ challenge_id: manifest.id, service_id: manifest.service_id })),
      'checker/status.json': Buffer.from(JSON.stringify(manifest.checker)),
      'service/app.py': Buffer.from('print("ok")\n'),
    });
    const form = new FormData();
    form.set('_csrf', csrf);
    form.set('version', '1.0.0');
    form.set('package', new Blob([bytes], { type: 'application/gzip' }), 'challenge.gz');
    const badForm = new FormData();
    badForm.set('_csrf', csrf);
    badForm.set('version', '2.0.0');
    badForm.set('package', new Blob([bytes], { type: 'application/gzip' }), 'challenge.gz');
    response = await request('/admin/challenges/import', { method: 'POST', body: badForm });
    assert.equal(response.status, 302);
    assert.equal(catalog.find(manifest.id), undefined);
    response = await request('/admin/challenges/import', { method: 'POST', body: form });
    assert.equal(response.status, 302);
    assert.equal(catalog.find(manifest.id).state, 'draft');
    assert.deepEqual(catalog.vmResults(manifest.id).map(row => row.target), ['team1', 'team2', 'team3']);
    assert.ok(catalog.vmResults(manifest.id).every(row => row.status === 'not_attempted'));
    response = await request('/admin/challenges/web.http-import');
    assert.equal(response.status, 200);
    const detailHtml = await response.text();
    assert.match(detailHtml, /not_checked/);
    assert.match(detailHtml, /team1/);
    assert.match(detailHtml, /Chưa tác động/);
    response = await request('/admin/challenges/web.http-import/archive', { method: 'POST', body: new URLSearchParams({ confirm_id: manifest.id }) });
    assert.equal(response.status, 403);
    assert.equal(catalog.find(manifest.id).state, 'draft');
    assert.equal(catalog.vmResults(manifest.id).length, 3);
    response = await request('/admin/challenges/web.http-import/archive', { method: 'POST', body: new URLSearchParams({ _csrf: csrf, confirm_id: manifest.id }) });
    assert.equal(response.status, 302);
    assert.equal(catalog.find(manifest.id).state, 'archived');
    assert.equal(catalog.vmResults(manifest.id).length, 6);
    response = await request('/admin/challenges/web.http-import/restore', { method: 'POST', body: new URLSearchParams({ _csrf: csrf, confirm_id: manifest.id, version: '1.0.0' }) });
    assert.equal(response.status, 302);
    assert.equal(catalog.find(manifest.id).state, 'draft');
    assert.equal(catalog.vmResults(manifest.id).length, 9);
    const db = require('../config/database');
    const eventId = db.prepare('INSERT INTO catalog_events(challenge_id,action,actor,detail) VALUES (?,?,?,?)')
      .run(manifest.id, 'vm_apply', 'operator', '{}').lastInsertRowid;
    db.prepare('INSERT INTO catalog_vm_results(event_id,challenge_id,target,status,detail) VALUES (?,?,?,?,?)')
      .run(eventId, manifest.id, 'team1', 'success', 'changed');
    assert.equal(catalog.vmResults(manifest.id)[0].actor, 'operator');
    response = await request('/admin/challenges/web.http-import');
    assert.match(await response.text(), /Thành công/);
  } finally {
    await new Promise(resolve => server.close(resolve));
    fs.rmSync(temporary, { recursive: true, force: true });
  }
});
