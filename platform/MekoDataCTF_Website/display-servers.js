'use strict';

require('dotenv').config();
const path = require('node:path');
const http = require('node:http');
const https = require('node:https');
const express = require('express');
const helmet = require('helmet');

const ROOT = __dirname;
const PUBLIC = path.join(ROOT, 'public');
const requireHttps = process.env.WEBSITE_REQUIRE_HTTPS === '1';
const configuredHost = process.env.HOST || '0.0.0.0';
const apiHost = ['0.0.0.0', '::'].includes(configuredHost) ? '127.0.0.1' : configuredHost;
const apiHostUrl = apiHost.includes(':') && !apiHost.startsWith('[') ? `[${apiHost}]` : apiHost;
const API_ORIGIN = new URL(process.env.WEBSITE_API_ORIGIN || `http://${apiHostUrl}:${process.env.PORT || 3000}`);
function configuredPort(name, fallback) {
  const port = Number(process.env[name] || fallback);
  if (!Number.isInteger(port) || port < 1 || port > 65535) throw new Error(`${name} must be a TCP port from 1 to 65535`);
  return port;
}
const VIEWERS = {
  scoreboard: { port: configuredPort('SCOREBOARD_PORT', 3001), page: '/scoreboard-ui/index.html' },
  battlefield: { port: configuredPort('BATTLEFIELD_PORT', 3002), page: '/battlefield.html' },
};
if (VIEWERS.scoreboard.port === VIEWERS.battlefield.port) throw new Error('SCOREBOARD_PORT and BATTLEFIELD_PORT must be different');
const CORE_PORT = Number(process.env.PORT || 3000);
if (Number.isInteger(CORE_PORT) && Object.values(VIEWERS).some(viewer => viewer.port === CORE_PORT)) {
  throw new Error('SCOREBOARD_PORT and BATTLEFIELD_PORT must not use the website PORT');
}
const ALLOWED_API = new Set([
  '/scoreboard/state',
  '/scoreboard/stream',
  '/scoreboard/data/tick-status',
  '/scoreboard/data/teams',
  '/scoreboard/data/arena',
]);

function proxyPublicState(req, res, next) {
  const pathname = new URL(req.originalUrl, 'http://viewer.local').pathname;
  if (!ALLOWED_API.has(pathname)) return next();
  if (req.method !== 'GET' && req.method !== 'HEAD') return res.sendStatus(405);

  const target = new URL(req.originalUrl, API_ORIGIN);
  const headers = {
    ...req.headers,
    host: target.host,
    'x-forwarded-for': req.ip,
    'x-forwarded-proto': req.secure ? 'https' : 'http',
  };
  for (const name of ['connection', 'keep-alive', 'proxy-authenticate', 'proxy-authorization', 'te', 'trailer', 'transfer-encoding', 'upgrade']) {
    delete headers[name];
  }
  const transport = target.protocol === 'https:' ? https : http;
  const upstream = transport.request(target, { method: req.method, headers }, upstreamResponse => {
    const responseHeaders = {};
    for (const [name, value] of Object.entries(upstreamResponse.headers)) {
      if (!['connection', 'keep-alive', 'transfer-encoding', 'upgrade'].includes(name)) responseHeaders[name] = value;
    }
    res.writeHead(upstreamResponse.statusCode || 502, responseHeaders);
    upstreamResponse.pipe(res);
  });

  req.setTimeout(0);
  upstream.setTimeout(0);
  upstream.on('error', () => {
    if (!res.headersSent) res.status(502).type('text/plain').send('Scoreboard data service is unavailable.');
    else res.destroy();
  });
  req.on('aborted', () => upstream.destroy());
  req.pipe(upstream);
}

function createViewer(role) {
  const viewer = VIEWERS[role];
  if (!viewer) throw new Error(`Unknown display role: ${role}`);
  const app = express();
  app.disable('x-powered-by');
  const trustedProxies = (process.env.WEBSITE_TRUSTED_PROXIES || '').split(',').map(value => value.trim()).filter(Boolean);
  if (trustedProxies.length) app.set('trust proxy', trustedProxies);
  app.use(helmet({
    contentSecurityPolicy: {
      directives: { 'upgrade-insecure-requests': requireHttps ? [] : null },
    },
    strictTransportSecurity: requireHttps,
  }));
  app.get('/healthz', (_req, res) => res.json({ ok: true, role }));
  app.use(proxyPublicState);
  app.use(express.static(PUBLIC, { maxAge: process.env.NODE_ENV === 'production' ? '7d' : 0 }));
  app.get('/', (_req, res) => res.sendFile(path.join(PUBLIC, viewer.page)));
  return app;
}

function listen(app, role, port, host) {
  return new Promise((resolve, reject) => {
    const server = app.listen(port, host, () => {
      server.removeListener('error', reject);
      console.log(`[${role}] listening on http://${host === '0.0.0.0' ? '0.0.0.0' : host}:${port}`);
      resolve(server);
    });
    server.once('error', reject);
  });
}

async function startDisplayServers({ host = process.env.VIEWER_HOST || process.env.HOST || '0.0.0.0', roles = Object.keys(VIEWERS) } = {}) {
  const servers = [];
  try {
    for (const role of roles) {
      const { port } = VIEWERS[role];
      servers.push(await listen(createViewer(role), role, port, host));
    }
    return servers;
  } catch (error) {
    await Promise.all(servers.map(server => new Promise(resolve => server.close(resolve))));
    throw error;
  }
}

if (require.main === module) {
  const role = process.argv[2];
  const roles = role ? [role] : Object.keys(VIEWERS);
  startDisplayServers({ roles }).catch(error => {
    console.error(`[display-servers] ${error.code || error.message}`);
    process.exitCode = 1;
  });
}

module.exports = { startDisplayServers, createViewer };
