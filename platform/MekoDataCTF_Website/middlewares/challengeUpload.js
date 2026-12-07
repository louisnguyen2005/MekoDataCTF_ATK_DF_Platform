'use strict';

const { parseMultipart } = require('../helpers/multipart');
const { uploadSlot } = require('./traffic');

module.exports = async function challengeUpload(req, res, next) {
  if (req.method !== 'POST' || req.path !== '/admin/challenges/import') return next();
  if (req.user?.role !== 'admin') return res.status(403).send('Admin required');
  if (!req.is('multipart/form-data')) return res.status(415).send('Multipart form required');
  const release = uploadSlot(req, res, { html: true });
  if (!release) return;
  try {
    const result = await parseMultipart(req, { maxBytes: 50 * 1024 * 1024 + 65536, maxFileBytes: 50 * 1024 * 1024, maxFiles: 1 });
    res.once('finish', release);
    res.once('close', release);
    req.body = result.fields;
    req.challengeUpload = result.files[0];
    next();
  } catch (err) {
    release();
    res.status(err.status || 400).send(err.message);
  }
};
