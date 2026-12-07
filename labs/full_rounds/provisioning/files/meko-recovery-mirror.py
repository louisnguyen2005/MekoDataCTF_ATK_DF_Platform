#!/usr/bin/env python3
"""Root-only archive mirror endpoint on the checker VM."""
import argparse
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import sys
import zipfile

ROOT = Path('/var/lib/meko-recovery/mirror')
GROUPS = ('web', 'curveball', 'padding_oracle', 'rsa_broadcast', 'pwnrev')
MAX_BYTES = 96 * 1024 * 1024
MAX_SOURCE_BYTES = 64 * 1024 * 1024


def checked(team, group=None, version=None):
    if not re.fullmatch(r'team(?:10|[1-9])', team):
        raise ValueError('Invalid team.')
    if group is not None and group not in GROUPS:
        raise ValueError('Invalid group.')
    if version is not None and not re.fullmatch(r'[0-9a-f]{64}', version):
        raise ValueError('Invalid version.')


def folder(team, group=None):
    path = ROOT / team
    if group:
        path = path / group
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(path, 0o700)
    return path


def verify(data, group, version):
    if len(data) > MAX_BYTES:
        raise ValueError('Archive too large.')
    digest = hashlib.sha256()
    total = 0
    seen = set()
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        manifest = json.loads(zf.read('manifest.json'))
        if manifest.get('id') != version or manifest.get('group') != group:
            raise ValueError('Archive metadata mismatch.')
        rows = manifest.get('files', [])
        if not isinstance(rows, list) or not rows or len(rows) > 3000:
            raise ValueError('Invalid file manifest.')
        for row in rows:
            name = row['name']
            path = PurePosixPath(name)
            if name.startswith('/') or '..' in path.parts or name in seen:
                raise ValueError('Unsafe archive path.')
            seen.add(name)
            contents = zf.read('source/' + name)
            total += len(contents)
            if len(contents) > 20 * 1024 * 1024 or total > MAX_SOURCE_BYTES:
                raise ValueError('Source exceeds limit.')
            sha = hashlib.sha256(contents).hexdigest()
            if sha != row['sha256'] or len(contents) != row['size']:
                raise ValueError('Archive integrity failure.')
            mode = int(row['mode']) & 0o777
            digest.update(json.dumps([name, mode, sha], separators=(',', ':')).encode('utf-8'))
    if digest.hexdigest() != version:
        raise ValueError('Archive hash mismatch.')
    return len(seen)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('list', 'put', 'get'))
    parser.add_argument('team')
    parser.add_argument('group', nargs='?')
    parser.add_argument('version', nargs='?')
    args = parser.parse_args()
    if os.geteuid() != 0:
        raise PermissionError('Mirror manager requires root.')
    checked(args.team, args.group, args.version)
    if args.action == 'list':
        result = {}
        for group in GROUPS:
            result[group] = sorted(p.stem for p in folder(args.team, group).glob('*.zip')
                                   if re.fullmatch(r'[0-9a-f]{64}', p.stem))
        print(json.dumps({'team': args.team, 'groups': result}))
        return
    if not args.group or not args.version:
        parser.error('group and version required')
    target_folder = folder(args.team, args.group)
    archive = target_folder / f'{args.version}.zip'
    if args.action == 'get':
        data = archive.read_bytes()
        verify(data, args.group, args.version)
        sys.stdout.buffer.write(data)
        return
    data = sys.stdin.buffer.read(MAX_BYTES + 1)
    count = verify(data, args.group, args.version)
    tmp = archive.with_suffix('.tmp')
    try:
        tmp.write_bytes(data)
        os.chmod(tmp, 0o600)
        os.replace(tmp, archive)
        stored = sorted(target_folder.glob('*.zip'), key=lambda p: p.stat().st_mtime)
        for old in stored[:-100]:
            old.unlink()
    finally:
        tmp.unlink(missing_ok=True)
    print(json.dumps({'stored': args.version, 'files': count,
                      'at': datetime.now(timezone.utc).isoformat()}))


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(json.dumps({'error': f'{type(exc).__name__}: {exc}'}), file=sys.stderr)
        raise SystemExit(1)
