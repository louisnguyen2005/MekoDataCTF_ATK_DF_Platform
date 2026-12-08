#!/usr/bin/env python3
"""Stage and select immutable checker versions for stopped ForcAD rounds."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'challenge_deploy'))
from agent import unpack_package

ID = re.compile(r'^[a-z0-9]+(?:[._-][a-z0-9]+)*$')
VER = re.compile(r'^[0-9]+\.[0-9]+\.[0-9]+(?:-[a-zA-Z0-9.-]+)?$')
LAB = {'web': 'full_rounds', 'pwn': 'full_rounds', 'rev': 'full_rounds',
       'blockchain': 'full_rounds', 'crypto': 'full_rounds_crypto'}


def _write_atomic(root, path, data, mode):
    root = Path(root).absolute()
    path = Path(path).absolute()
    try:
        relative_parent = path.parent.relative_to(root)
    except ValueError as error:
        raise ValueError('destination escapes checker root') from error
    root.mkdir(parents=True, mode=0o755, exist_ok=True)
    if root.is_symlink() or root.resolve() != root:
        raise ValueError('unsafe checker root')
    os.chmod(root, 0o755)
    current = root
    for part in relative_parent.parts:
        current = current / part
        current.mkdir(mode=0o755, exist_ok=True)
        if current.is_symlink() or not current.is_dir():
            raise ValueError('unsafe checker directory')
        os.chmod(current, 0o755)
    if path.is_symlink():
        raise ValueError('symlink destination')
    temp = path.with_name(path.name + f'.{os.getpid()}.tmp')
    try:
        temp.write_bytes(data)
        temp.chmod(mode)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def _read_registry(root):
    root = Path(root).absolute()
    file = root / 'registry.json'
    if root.is_symlink() or root.resolve() != root:
        raise ValueError('unsafe checker root')
    if not file.exists():
        return {'schema_version': 1, 'challenges': {}}
    info = file.lstat()
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode) or info.st_size > 4 * 1024 * 1024 or info.st_mode & 0o022:
        raise ValueError('unsafe checker registry')
    data = json.loads(file.read_text(encoding='utf8'))
    if data.get('schema_version') != 1 or not isinstance(data.get('challenges'), dict):
        raise ValueError('invalid registry')
    return data


def package_for(db, store, challenge, version):
    row = db.execute('SELECT digest FROM catalog_versions WHERE challenge_id=? AND version=?',
                     (challenge, version)).fetchone()
    if not row or not re.fullmatch(r'[0-9a-f]{64}', row[0]):
        raise ValueError('catalog package missing')
    digest = row[0]
    source = Path(store) / digest
    if source.is_symlink() or not source.is_file():
        raise ValueError('immutable package missing')
    package = source.read_bytes()
    if hashlib.sha256(package).hexdigest() != digest:
        raise ValueError('immutable package integrity failure')
    return digest, package


def _validate_actor(actor):
    if not isinstance(actor, str) or not actor.strip() or len(actor) > 128:
        raise ValueError('operator identity required')


def _audit_start(db_path, challenge, action, actor, detail):
    _validate_actor(actor)
    with sqlite3.connect(db_path, timeout=10) as db:
        event_id = db.execute('INSERT INTO catalog_events(challenge_id,action,actor,detail) VALUES (?,?,?,?)',
                              (challenge, action, actor, json.dumps({**detail, 'result': 'started'}, sort_keys=True))).lastrowid
    return event_id


def _audit_finish(db_path, event_id, detail, result):
    with sqlite3.connect(db_path, timeout=10) as db:
        db.execute('UPDATE catalog_events SET detail=? WHERE id=?',
                   (json.dumps({**detail, 'result': result}, sort_keys=True), event_id))


def _stage(db_path, store, root, challenge, version, checker_key, port):
    if not ID.fullmatch(challenge) or not VER.fullmatch(version):
        raise ValueError('invalid challenge/version')
    if len(checker_key) < 24 or not 1 <= port <= 65535:
        raise ValueError('invalid checker config')
    with sqlite3.connect(db_path) as db:
        digest, package = package_for(db, store, challenge, version)
    files = unpack_package(package, challenge, version, digest)
    manifest = json.loads(files['manifest.json'])
    checker = manifest.get('checker', {})
    entrypoint = checker.get('entrypoint')
    if (checker.get('available') is not True or not isinstance(entrypoint, str) or
            not entrypoint.startswith('checker/') or entrypoint not in files):
        raise ValueError('challenge has no usable checker')
    category = manifest.get('category')
    if category not in LAB:
        raise ValueError('unsupported challenge category')
    registry = _read_registry(root)
    existing = registry['challenges'].get(challenge)
    if existing and existing['lab'] != LAB[category]:
        raise ValueError('cannot move a challenge between labs')
    if existing and version in existing['versions'] and existing['versions'][version]['digest'] != digest:
        raise ValueError('version already has a different package digest')
    checker_path = f'releases/{challenge}/{version}/{digest}/checker.py'
    secret_path = f'private/{challenge}/{version}.json'
    source = files[entrypoint]
    checker_digest = hashlib.sha256(source).hexdigest()
    release = {'digest': digest, 'checker': checker_path, 'checker_sha256': checker_digest, 'secret': secret_path}
    if existing and version in existing['versions'] and existing['versions'][version] != release:
        raise ValueError('immutable checker release changed')
    destination = root / checker_path
    if destination.exists() and hashlib.sha256(destination.read_bytes()).hexdigest() != checker_digest:
        raise ValueError('checker file differs from immutable release')
    config_data = json.dumps({'checker_key': checker_key, 'port': port}).encode()
    existing_secret = root / secret_path
    if existing_secret.exists() and existing_secret.read_bytes() != config_data:
        raise ValueError('checker config for this version is immutable')
    _write_atomic(root, destination, source, 0o644)
    runtime_source = Path(__file__).resolve().parents[2] / 'platform/ForcAD-demo/checkers/dynamic/runner.py'
    _write_atomic(root, root / 'runner.py', runtime_source.read_bytes(), 0o644)
    _write_atomic(root, existing_secret, config_data, 0o600)
    launcher = root / 'launchers' / f'{challenge}.py'
    launcher_source = ("#!/usr/bin/env python3\nfrom pathlib import Path\nimport sys\n"
                       "sys.path.insert(0, str(Path(__file__).resolve().parent.parent))\n"
                       f"from runner import main\nsys.exit(main({challenge!r}))\n")
    _write_atomic(root, launcher, launcher_source.encode(), 0o755)
    if not existing:
        existing = {'lab': LAB[category], 'active_version': None, 'versions': {}}
        registry['challenges'][challenge] = existing
    existing['versions'][version] = release
    _write_atomic(root, root / 'registry.json', json.dumps(registry, sort_keys=True, indent=2).encode(), 0o644)
    return release


def stage(db_path, store, root, challenge, version, checker_key, port, actor):
    _validate_actor(actor)
    event_id = _audit_start(db_path, challenge, 'checker_stage', actor,
                            {'version': version, 'target': 'forcad'})
    try:
        result = _stage(db_path, store, root, challenge, version, checker_key, port)
    except Exception as error:
        _audit_finish(db_path, event_id, {'version': version, 'target': 'forcad',
                                         'error_type': type(error).__name__}, 'failed')
        raise
    _audit_finish(db_path, event_id, {'version': version, 'target': 'forcad',
                                     'digest': result['digest']}, 'staged')
    return result


def _select(db_path, root, challenge, version):
    if not ID.fullmatch(challenge) or (version is not None and not VER.fullmatch(version)):
        raise ValueError('invalid challenge/version')
    registry = _read_registry(root)
    entry = registry['challenges'].get(challenge)
    if not entry or (version is not None and version not in entry['versions']):
        raise ValueError('checker release not staged')
    entry['active_version'] = version
    _write_atomic(root, root / 'registry.json', json.dumps(registry, sort_keys=True, indent=2).encode(), 0o644)
    return {'challenge_id': challenge, 'active_version': version}


def select(db_path, root, challenge, version, actor):
    _validate_actor(actor)
    action = 'checker_select' if version else 'checker_deactivate'
    event_id = _audit_start(db_path, challenge, action, actor, {'version': version, 'target': 'forcad'})
    try:
        result = _select(db_path, root, challenge, version)
    except Exception as error:
        _audit_finish(db_path, event_id, {'version': version, 'target': 'forcad',
                                         'error_type': type(error).__name__}, 'failed')
        raise
    _audit_finish(db_path, event_id, {'version': version, 'target': 'forcad',
                                     'resulting_version': version}, 'selected' if version else 'deactivated')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path('/checkers/dynamic'))
    parser.add_argument('--actor', required=True, help='Authenticated operator ID for the audit log')
    sub = parser.add_subparsers(dest='action', required=True)
    stage_p = sub.add_parser('stage')
    stage_p.add_argument('--db', required=True)
    stage_p.add_argument('--store', required=True)
    stage_p.add_argument('--challenge', required=True)
    stage_p.add_argument('--version', required=True)
    stage_p.add_argument('--checker-key-file', type=Path, required=True)
    stage_p.add_argument('--port', type=int, required=True)
    select_p = sub.add_parser('select')
    select_p.add_argument('--db', required=True)
    select_p.add_argument('--challenge', required=True)
    select_p.add_argument('--version')
    args = parser.parse_args()
    try:
        if args.action == 'stage':
            key_file = args.checker_key_file
            if key_file.is_symlink() or not key_file.is_file() or key_file.stat().st_mode & 0o077:
                raise ValueError('checker key file missing or permissions exceed 0600')
            result = stage(args.db, args.store, args.root, args.challenge, args.version,
                           key_file.read_text(encoding='utf8').strip(), args.port, args.actor)
        else:
            result = select(args.db, args.root, args.challenge, args.version, args.actor)
        print(json.dumps(result, sort_keys=True))
    except (ValueError, OSError, sqlite3.Error, KeyError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
