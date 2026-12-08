'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const http = require('node:http');

test('display ports serve distinct screens and proxy only public state', async () => {
  const api = http.createServer((req, res) => {
    if (req.url === '/scoreboard/state') return res.writeHead(200, { 'content-type': 'application/json' }).end('{"ok":true,"teams":[]}');
    res.writeHead(404).end('missing');
  });
  await new Promise(resolve => api.listen(0, '127.0.0.1', resolve));
  process.env.WEBSITE_API_ORIGIN = `http://127.0.0.1:${api.address().port}`;
  process.env.PORT = '3000';
  const { createViewer } = require('../display-servers');
  const scoreboard = createViewer('scoreboard').listen(0, '127.0.0.1');
  const battlefield = createViewer('battlefield').listen(0, '127.0.0.1');
  await Promise.all([scoreboard, battlefield].map(server => new Promise(resolve => server.once('listening', resolve))));
  const boardUrl = `http://127.0.0.1:${scoreboard.address().port}`;
  const battleUrl = `http://127.0.0.1:${battlefield.address().port}`;
  try {
    let response = await fetch(boardUrl);
    assert.equal(response.status, 200);
    assert.doesNotMatch(response.headers.get('content-security-policy') || '', /upgrade-insecure-requests/);
    assert.equal(response.headers.get('strict-transport-security'), null);
    assert.match(await response.text(), /score-rows/);
    response = await fetch(battleUrl);
    assert.equal(response.status, 200);
    assert.match(await response.text(), /arena-canvas/);
    response = await fetch(boardUrl + '/scoreboard/state');
    assert.equal(response.status, 200);
    assert.deepEqual(await response.json(), { ok: true, teams: [] });
    response = await fetch(boardUrl + '/scoreboard/state', { method: 'POST' });
    assert.equal(response.status, 405);
    response = await fetch(boardUrl + '/admin/challenges');
    assert.equal(response.status, 404);
    response = await fetch(boardUrl + '/healthz');
    assert.deepEqual(await response.json(), { ok: true, role: 'scoreboard' });
    response = await fetch(battleUrl + '/healthz');
    assert.deepEqual(await response.json(), { ok: true, role: 'battlefield' });
  } finally {
    await Promise.all([scoreboard, battlefield, api].map(server => new Promise(resolve => server.close(resolve))));
  }
});
