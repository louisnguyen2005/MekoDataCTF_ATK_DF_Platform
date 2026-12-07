#!/usr/bin/python3
"""Root-owned package release agent for one team VM. Never starts challenge code."""

import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import zlib

ROOT = Path(os.environ.get('MEKO_CHALLENGE_RELEASE_ROOT', '/var/lib/meko-challenge-library'))
ID = re.compile(r'^[a-z0-9]+(?:[._-][a-z0-9]+)*$')
VERSION = re.compile(r'^[0-9]+\.[0-9]+\.[0-9]+(?:-[a-zA-Z0-9.-]+)?$')
DIGEST = re.compile(r'^[0-9a-f]{64}$')
MAX_PACKAGE = 50 * 1024 * 1024
MAX_UNPACKED = 100 * 1024 * 1024
MAX_FILE = 20 * 1024 * 1024


def safe_dir(path):
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.is_symlink() or not path.is_dir():
        raise ValueError('unsafe release directory')


def atomic_json(path, value):
    fd, name = tempfile.mkstemp(prefix='.state-', dir=path.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, 'w', encoding='utf8') as stream:
            json.dump(value, stream, sort_keys=True)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def read_state(path):
    if not path.exists():
        return {'current': None, 'previous': None}
    if path.is_symlink():
        raise ValueError('unsafe state file')
    value = json.loads(path.read_text(encoding='utf8'))
    if not isinstance(value, dict) or set(value) != {'current', 'previous'}:
        raise ValueError('invalid release state document')
    for item in value.values():
        if item is not None and (not isinstance(item, dict) or not VERSION.fullmatch(item.get('version', '')) or not DIGEST.fullmatch(item.get('digest', ''))):
            raise ValueError('invalid release state')
    return value


def unpack_package(data, challenge_id, version, digest):
    if len(data) > MAX_PACKAGE or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError('package SHA-256 mismatch or size limit')
    decompressor = zlib.decompressobj(16 + zlib.MAX_WBITS)
    decoded = decompressor.decompress(data, MAX_UNPACKED + 1)
    if len(decoded) > MAX_UNPACKED or not decompressor.eof or decompressor.unused_data:
        raise ValueError('package decompression limit or trailing data')
    decoded += decompressor.flush()
    if len(decoded) > MAX_UNPACKED:
        raise ValueError('package decompression limit')
    bundle = json.loads(decoded)
    if bundle.get('format') != 'meko-challenge-package-v1' or not isinstance(bundle.get('entries'), list):
        raise ValueError('unsupported package format')
    manifest = bundle.get('manifest')
    if not isinstance(manifest, dict) or manifest.get('id') != challenge_id or manifest.get('version') != version:
        raise ValueError('package identity mismatch')
    files = {}
    total = 0
    for entry in bundle['entries']:
        if not isinstance(entry, list) or len(entry) != 2:
            raise ValueError('invalid package entry')
        name, encoded = entry
        if not isinstance(name, str) or not name or len(name) >= 256 or '\\' in name or name.startswith('/') or any(part in ('', '.', '..') for part in name.split('/')) or name in files or name == 'package.gz':
            raise ValueError('unsafe package path')
        if not isinstance(encoded, str):
            raise ValueError('invalid package entry encoding')
        value = base64.b64decode(encoded, validate=True)
        total += len(value)
        if len(value) > MAX_FILE or total > MAX_PACKAGE:
            raise ValueError('package file size limit')
        files[name] = value
    configuration = manifest.get('configuration')
    if ('manifest.json' not in files or json.loads(files['manifest.json']) != manifest or
            not isinstance(configuration, str) or not configuration.startswith('config/') or configuration not in files or
            not any(name.startswith('service/') for name in files)):
        raise ValueError('incomplete package')
    deployment = json.loads(files[configuration])
    if deployment.get('challenge_id') != challenge_id or deployment.get('service_id') != manifest.get('service_id'):
        raise ValueError('package configuration identity mismatch')
    return files


def release_dir(challenge, digest):
    return ROOT / challenge / 'releases' / digest


def verify_release(challenge, state):
    if state is None:
        return
    directory = release_dir(challenge, state['digest'])
    archive = directory / 'package.gz'
    if directory.is_symlink() or not directory.is_dir() or archive.is_symlink() or not archive.is_file():
        raise ValueError('release missing or unsafe')
    if hashlib.sha256(archive.read_bytes()).hexdigest() != state['digest']:
        raise ValueError('release archive digest mismatch')


def run(action, challenge, version=None, digest=None, package=None):
    if not ID.fullmatch(challenge):
        raise ValueError('invalid challenge ID')
    if action in ('apply', 'restore') and (not VERSION.fullmatch(version or '') or not DIGEST.fullmatch(digest or '')):
        raise ValueError('invalid release version or digest')
    challenge_dir = ROOT / challenge
    if action == 'status' and not challenge_dir.exists():
        return {'action': action, 'challenge_id': challenge, 'current': None, 'previous': None}
    safe_dir(ROOT)
    safe_dir(challenge_dir)
    releases = challenge_dir / 'releases'
    safe_dir(releases)
    state_path = challenge_dir / 'state.json'
    state = read_state(state_path)
    current, previous = state['current'], state['previous']
    if action == 'status':
        verify_release(challenge, current)
        return {'action': action, 'challenge_id': challenge, 'current': current, 'previous': previous}
    if action in ('apply', 'restore'):
        files = unpack_package(package or b'', challenge, version, digest)
        destination = release_dir(challenge, digest)
        if destination.exists():
            if destination.is_symlink() or not destination.is_dir() or not (destination / 'manifest.json').is_file() or not (destination / 'package.gz').is_file():
                raise ValueError('existing release is unsafe')
            if hashlib.sha256((destination / 'package.gz').read_bytes()).hexdigest() != digest:
                raise ValueError('existing release digest mismatch')
            if json.loads((destination / 'manifest.json').read_text(encoding='utf8')).get('version') != version:
                raise ValueError('existing release identity mismatch')
        else:
            staged = Path(tempfile.mkdtemp(prefix='.release-', dir=releases))
            try:
                os.chmod(staged, 0o700)
                for name, content in files.items():
                    target = staged.joinpath(*name.split('/'))
                    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                    with target.open('xb') as stream:
                        stream.write(content)
                    target.chmod(0o600)
                archive = staged / 'package.gz'
                archive.write_bytes(package)
                archive.chmod(0o600)
                os.replace(staged, destination)
            finally:
                if staged.exists():
                    shutil.rmtree(staged)
        wanted = {'version': version, 'digest': digest}
        if current == wanted:
            return {'action': action, 'challenge_id': challenge, 'changed': False, 'current': current}
        atomic_json(state_path, {'current': wanted, 'previous': current})
        return {'action': action, 'challenge_id': challenge, 'changed': True, 'current': wanted, 'previous': current}
    if action == 'remove':
        if current is None:
            return {'action': action, 'challenge_id': challenge, 'changed': False, 'current': None}
        atomic_json(state_path, {'current': None, 'previous': current})
        return {'action': action, 'challenge_id': challenge, 'changed': True, 'current': None, 'previous': current}
    if action == 'rollback':
        if not state_path.exists():
            raise ValueError('no valid previous release to roll back to')
        verify_release(challenge, previous)
        atomic_json(state_path, {'current': previous, 'previous': current})
        return {'action': action, 'challenge_id': challenge, 'changed': True, 'current': previous, 'previous': current}
    raise ValueError('unsupported action')


def main(argv):
    if len(argv) < 3 or argv[1] not in ('status', 'apply', 'remove', 'rollback', 'restore'):
        raise ValueError('usage: agent.py status|apply|remove|rollback|restore ID [VERSION DIGEST]')
    action, challenge = argv[1:3]
    if action in ('apply', 'restore'):
        if len(argv) != 5:
            raise ValueError('version and digest required')
        result = run(action, challenge, argv[3], argv[4], sys.stdin.buffer.read(MAX_PACKAGE + 1))
    else:
        if len(argv) != 3:
            raise ValueError('unexpected arguments')
        result = run(action, challenge)
    print(json.dumps({'ok': True, **result}, sort_keys=True))


if __name__ == '__main__':
    try:
        main(sys.argv)
    except (ValueError, OSError, json.JSONDecodeError, UnicodeError) as exc:
        print(json.dumps({'ok': False, 'error': str(exc)}), file=sys.stderr)
        sys.exit(1)
