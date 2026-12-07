'use strict';

const catalog = require('./challengeCatalog');
const packages = require('./challengePackage');

function inspect(bytes) {
  const { manifest, files } = packages.decode(bytes);
  if (!manifest || typeof manifest !== 'object' || Array.isArray(manifest)) throw new Error('Thiếu manifest hợp lệ');
  catalog.validate(manifest);
  if (manifest.package_format !== 'meko-challenge-package-v1') throw new Error('Sai định dạng gói');
  if (!files['manifest.json']) throw new Error('Thiếu manifest.json');
  let embedded;
  try { embedded = JSON.parse(files['manifest.json'].toString('utf8')); }
  catch (_) { throw new Error('manifest.json không phải JSON hợp lệ'); }
  if (JSON.stringify(embedded) !== JSON.stringify(manifest)) throw new Error('Manifest trong gói không khớp manifest.json');
  if (typeof manifest.configuration !== 'string' || !manifest.configuration.startsWith('config/') || !files[manifest.configuration]) throw new Error('Thiếu cấu hình triển khai');
  let configuration;
  try { configuration = JSON.parse(files[manifest.configuration].toString('utf8')); }
  catch (_) { throw new Error('Cấu hình triển khai không phải JSON hợp lệ'); }
  if (configuration.challenge_id !== manifest.id || configuration.service_id !== manifest.service_id) throw new Error('Cấu hình không khớp challenge/service');
  if (!Object.keys(files).some(name => name.startsWith('service/'))) throw new Error('Thiếu mã nguồn service');
  if (!manifest.checker || typeof manifest.checker.available !== 'boolean') throw new Error('Thiếu trạng thái checker');
  if (manifest.checker.available && (typeof manifest.checker.entrypoint !== 'string' || !manifest.checker.entrypoint.startsWith('checker/') || !files[manifest.checker.entrypoint])) throw new Error('Thiếu checker entrypoint');
  if (files['checker/status.json']) {
    let status;
    try { status = JSON.parse(files['checker/status.json'].toString('utf8')); }
    catch (_) { throw new Error('Trạng thái checker không phải JSON hợp lệ'); }
    if (status.available !== manifest.checker.available || status.entrypoint !== manifest.checker.entrypoint) throw new Error('Trạng thái checker không khớp manifest');
  }
  return { manifest, files: Object.keys(files).sort(), checkerReady: manifest.checker.available };
}

function importDraft(bytes, expectedVersion, actor, targets = []) {
  const result = inspect(bytes);
  const { manifest } = result;
  if (expectedVersion !== manifest.version) throw new Error('Phiên bản đã chọn không khớp manifest');
  if (catalog.versions(manifest.id).some(row => row.version === manifest.version)) throw new Error('Phiên bản này đã tồn tại');
  const existing = catalog.find(manifest.id);
  if (existing && (existing.category !== manifest.category || existing.service_id !== manifest.service_id)) throw new Error('ID đã thuộc service khác');
  if (existing?.state === 'active') throw new Error('Challenge đang hoạt động; không thể thêm phiên bản trong luồng local');
  if (existing?.state === 'archived') throw new Error('Khôi phục challenge trước khi thêm phiên bản');
  const saved = catalog.addVersion(manifest, bytes, actor, targets);
  return { ...saved, checkerReady: result.checkerReady, files: result.files.length };
}

module.exports = { inspect, importDraft };
