#!/usr/bin/env python3
"""Stage and select immutable checker versions for stopped ForcAD rounds."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'challenge_deploy'))
from agent import unpack_package

ID = re.compile(r'^[a-z0-9]+(?:[._-][a-z0-9]+)*$')
VER = re.compile(r'^[0-9]+\.[0-9]+\.[0-9]+(?:-[a-zA-Z0-9.-]+)?$')
LAB = {'web': 'full_rounds', 'pwn': 'full_rounds', 'rev': 'full_rounds',
       'blockchain': 'full_rounds', 'crypto': 'full_rounds_crypto'}


def _write_atomic(path, data, mode):
    path.parent.mkdir(parents=True, exist_ok=True)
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
    file = root / 'registry.json'
    if not file.exists():
        return {'schema_version': 1, 'challenges': {}}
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


def stage(db_path, store, root, challenge, version, checker_key, port):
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
    _write_atomic(destination, source, 0o644)
    runtime_source = Path(__file__).resolve().parents[2] / 'platform/ForcAD-demo/checkers/dynamic/runner.py'
    _write_atomic(root / 'runner.py', runtime_source.read_bytes(), 0o644)
    _write_atomic(existing_secret, config_data, 0o600)
    launcher = root / 'launchers' / f'{challenge}.py'
    launcher_source = ("#!/usr/bin/env python3\nfrom pathlib import Path\nimport sys\n"
                       "sys.path.insert(0, str(Path(__file__).resolve().parent.parent))\n"
                       f"from runner import main\nsys.exit(main({challenge!r}))\n")
    _write_atomic(launcher, launcher_source.encode(), 0o755)
    if not existing:
        existing = {'lab': LAB[category], 'active_version': None, 'versions': {}}
        registry['challenges'][challenge] = existing
    existing['versions'][version] = release
    _write_atomic(root / 'registry.json', json.dumps(registry, sort_keys=True, indent=2).encode(), 0o644)
    return release


def select(root, challenge, version):
    if not ID.fullmatch(challenge) or (version is not None and not VER.fullmatch(version)):
        raise ValueError('invalid challenge/version')
    registry = _read_registry(root)
    entry = registry['challenges'].get(challenge)
    if not entry or (version is not None and version not in entry['versions']):
        raise ValueError('checker release not staged')
    entry['active_version'] = version
    _write_atomic(root / 'registry.json', json.dumps(registry, sort_keys=True, indent=2).encode(), 0o644)
    return {'challenge_id': challenge, 'active_version': version}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path('/checkers/dynamic'))
    sub = parser.add_subparsers(dest='action', required=True)
    stage_p = sub.add_parser('stage')
    stage_p.add_argument('--db', required=True)
    stage_p.add_argument('--store', required=True)
    stage_p.add_argument('--challenge', required=True)
    stage_p.add_argument('--version', required=True)
    stage_p.add_argument('--checker-key-file', type=Path, required=True)
    stage_p.add_argument('--port', type=int, required=True)
    select_p = sub.add_parser('select')
    select_p.add_argument('--challenge', required=True)
    select_p.add_argument('--version')
    args = parser.parse_args()
    try:
        if args.action == 'stage':
            key_file = args.checker_key_file
            if key_file.is_symlink() or not key_file.is_file() or key_file.stat().st_mode & 0o077:
                raise ValueError('checker key file missing or permissions exceed 0600')
            result = stage(args.db, args.store, args.root, args.challenge, args.version,
                           key_file.read_text(encoding='utf8').strip(), args.port)
        else:
            result = select(args.root, args.challenge, args.version)
        print(json.dumps(result, sort_keys=True))
    except (ValueError, OSError, sqlite3.Error, KeyError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
