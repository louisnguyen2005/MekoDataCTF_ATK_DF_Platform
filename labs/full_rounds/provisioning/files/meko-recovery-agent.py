#!/usr/bin/env python3
"""Root-only source history and rollback for one MekoDataCTF team VM.

The command line accepts only a fixed service name and a content hash. It never
accepts a filesystem path, shell command, flag, or token from the caller.
"""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import secrets
import socket
import stat
import subprocess
import sys
import time
from urllib.request import urlopen
import zipfile

ROOT = Path('/var/lib/meko-recovery')
GROUPS = {
    'web': (Path('/opt/meko-boutique'), ('meko-boutique.service',)),
    'curveball': (Path('/opt/meko-crypto/challenges/curveball'), ('meko-crypto@curveball.service',)),
    'padding_oracle': (Path('/opt/meko-crypto/challenges/padding_oracle'), ('meko-crypto@padding_oracle.service',)),
    'rsa_broadcast': (Path('/opt/meko-crypto/challenges/rsa_broadcast'), ('meko-crypto@rsa_broadcast.service',)),
    'pwnrev': (Path('/opt/meko-challenges'), ('meko-challenges.service', 'meko-challenge-flag-agent.service')),
}
SKIP_DIRS = {'.git', '__pycache__', '.venv', 'venv', 'node_modules', 'data', 'flags', 'cache', 'logs'}
SKIP_NAMES = {'.env', 'compose.env', 'agent.json', 'staff.env', 'service.json'}
MAX_FILES = 3000
MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_TOTAL_BYTES = 64 * 1024 * 1024
MAX_ARCHIVE_BYTES = 96 * 1024 * 1024
KEEP = 100


def require_root():
    if os.geteuid() != 0:
        raise PermissionError('Recovery agent requires root.')


def ensure_store():
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(ROOT, 0o700)


@contextmanager
def locked():
    ensure_store()
    fd = os.open(ROOT / '.lock', os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


def storage(group):
    path = ROOT / group
    path.mkdir(mode=0o700, exist_ok=True)
    os.chmod(path, 0o700)
    return path


def inventory(source):
    if not source.is_dir() or source.is_symlink():
        raise RuntimeError(f'Source directory unavailable: {source}')
    found = []
    total = 0
    for base, dirs, files in os.walk(source, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not (Path(base) / d).is_symlink())
        for name in sorted(files):
            path = Path(base) / name
            if name in SKIP_NAMES or name.startswith('.') or name.lower().startswith('flag'):
                continue
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode):
                continue
            if info.st_size > MAX_FILE_BYTES:
                raise RuntimeError(f'Source file exceeds limit: {path.relative_to(source)}')
            total += info.st_size
            if total > MAX_TOTAL_BYTES or len(found) >= MAX_FILES:
                raise RuntimeError('Source snapshot exceeds file or byte limit.')
            rel = path.relative_to(source).as_posix()
            found.append((rel, path, info.st_mode & 0o777))
    if not found:
        raise RuntimeError(f'No source files found under {source}')
    return found


def read_index(group):
    path = storage(group) / 'index.json'
    if not path.exists():
        return []
    value = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(value, list):
        raise RuntimeError('Invalid history index.')
    return value


def write_index(group, records):
    folder = storage(group)
    tmp = folder / 'index.json.tmp'
    tmp.write_text(json.dumps(records, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    os.chmod(tmp, 0o600)
    os.replace(tmp, folder / 'index.json')


def snapshot(group):
    source, _ = GROUPS[group]
    entries = inventory(source)
    files = []
    digest = hashlib.sha256()
    actual_total = 0
    for rel, _, _ in entries:
        data, mode = safe_read(source, rel)
        actual_total += len(data)
        if len(data) > MAX_FILE_BYTES:
            raise RuntimeError('Source changed during snapshot; retry.')
        if actual_total > MAX_TOTAL_BYTES:
            raise RuntimeError('Source changed during snapshot; byte limit exceeded.')
        sha = hashlib.sha256(data).hexdigest()
        files.append((rel, data, mode, sha))
        digest.update(json.dumps([rel, mode, sha], separators=(',', ':')).encode('utf-8'))
    version = digest.hexdigest()
    records = read_index(group)
    if any(row['id'] == version for row in records) and (storage(group) / f'{version}.zip').is_file():
        return next(row for row in records if row['id'] == version)
    folder = storage(group)
    archive = folder / f'{version}.zip'
    tmp = folder / f'.{version}.tmp'
    manifest = {'id': version, 'group': group, 'files': [
        {'name': rel, 'mode': mode, 'sha256': sha, 'size': len(data)} for rel, data, mode, sha in files]}
    try:
        with zipfile.ZipFile(tmp, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=4) as zf:
            zf.writestr('manifest.json', json.dumps(manifest, separators=(',', ':')))
            for rel, data, _, _ in files:
                zf.writestr('source/' + rel, data)
        os.chmod(tmp, 0o600)
        os.replace(tmp, archive)
    finally:
        tmp.unlink(missing_ok=True)
    row = {'id': version, 'at': datetime.now(timezone.utc).isoformat(),
           'files': len(files), 'bytes': sum(len(data) for _, data, _, _ in files)}
    records.append(row)
    if len(records) > KEEP:
        old = records[:-KEEP]
        records = records[-KEEP:]
        for item in old:
            (folder / f"{item['id']}.zip").unlink(missing_ok=True)
    write_index(group, records)
    return row


def safe_name(name):
    pure = PurePosixPath(name)
    return bool(name and not name.startswith('/') and '..' not in pure.parts and
                all(part not in ('', '.') for part in pure.parts))


def load_archive(group, version):
    if len(version) != 64 or any(c not in '0123456789abcdef' for c in version):
        raise ValueError('Invalid version ID.')
    archive = storage(group) / f'{version}.zip'
    if not archive.is_file() or not any(row['id'] == version for row in read_index(group)):
        raise FileNotFoundError('Version not found.')
    result = {}
    total = 0
    digest = hashlib.sha256()
    with zipfile.ZipFile(archive) as zf:
        manifest = json.loads(zf.read('manifest.json'))
        if manifest.get('id') != version or manifest.get('group') != group:
            raise RuntimeError('Archive metadata mismatch.')
        for row in manifest.get('files', []):
            name = row['name']
            if not safe_name(name) or name in result or len(result) >= MAX_FILES:
                raise RuntimeError('Unsafe archive entry.')
            data = zf.read('source/' + name)
            total += len(data)
            if len(data) > MAX_FILE_BYTES or total > MAX_TOTAL_BYTES:
                raise RuntimeError('Archive size limit exceeded.')
            sha = hashlib.sha256(data).hexdigest()
            if sha != row['sha256'] or len(data) != row['size']:
                raise RuntimeError('Archive file integrity check failed.')
            mode = int(row['mode']) & 0o777
            digest.update(json.dumps([name, mode, sha], separators=(',', ':')).encode('utf-8'))
            result[name] = (data, mode)
    if digest.hexdigest() != version:
        raise RuntimeError('Archive integrity check failed.')
    return result


def import_version(group, version, payload):
    if len(version) != 64 or any(c not in '0123456789abcdef' for c in version):
        raise ValueError('Invalid version ID.')
    if len(payload) > MAX_ARCHIVE_BYTES:
        raise RuntimeError('Archive upload exceeds limit.')
    folder = storage(group)
    archive = folder / f'{version}.zip'
    tmp = folder / f'.{version}.import'
    previous = read_index(group)
    if archive.is_file() and any(row['id'] == version for row in previous):
        try:
            load_archive(group, version)
            return next(row for row in previous if row['id'] == version)
        except Exception:
            pass  # Repair a corrupt local archive from the checked mirror copy.
    row = {'id': version, 'at': datetime.now(timezone.utc).isoformat(),
           'files': 0, 'bytes': len(payload), 'imported': True}
    try:
        tmp.write_bytes(payload)
        os.chmod(tmp, 0o600)
        os.replace(tmp, archive)
        write_index(group, [item for item in previous if item['id'] != version] + [row])
        files = load_archive(group, version)
        row['files'] = len(files)
        write_index(group, [item for item in previous if item['id'] != version] + [row])
        return row
    except Exception:
        write_index(group, previous)
        archive.unlink(missing_ok=True)
        raise
    finally:
        tmp.unlink(missing_ok=True)


@contextmanager
def parent_fd(source, relative, create=False):
    if not safe_name(relative):
        raise RuntimeError('Unsafe source filename.')
    parts = PurePosixPath(relative).parts
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(source, flags)
    try:
        for part in parts[:-1]:
            try:
                child = os.open(part, flags, dir_fd=fd)
            except FileNotFoundError:
                if not create:
                    raise
                owner = os.fstat(fd)
                os.mkdir(part, mode=0o755, dir_fd=fd)
                child = os.open(part, flags, dir_fd=fd)
                os.fchown(child, owner.st_uid, owner.st_gid)
            os.close(fd)
            fd = child
        yield fd, parts[-1]
    finally:
        os.close(fd)


def safe_read(source, relative):
    with parent_fd(source, relative) as (directory, name):
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=directory)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode):
                raise RuntimeError('Source changed during snapshot.')
            chunks = []
            count = 0
            while True:
                part = os.read(fd, min(65536, MAX_FILE_BYTES + 1 - count))
                if not part:
                    break
                chunks.append(part)
                count += len(part)
                if count > MAX_FILE_BYTES:
                    raise RuntimeError('Source file exceeds limit.')
            return b''.join(chunks), info.st_mode & 0o777
        finally:
            os.close(fd)


def safe_unlink(source, relative):
    try:
        with parent_fd(source, relative) as (directory, name):
            os.unlink(name, dir_fd=directory)
    except FileNotFoundError:
        pass


def safe_write(source, relative, data, mode):
    with parent_fd(source, relative, create=True) as (directory, name):
        try:
            current = os.stat(name, dir_fd=directory, follow_symlinks=False)
            owner = current if stat.S_ISREG(current.st_mode) else os.fstat(directory)
        except FileNotFoundError:
            owner = os.fstat(directory)
        temporary = '.meko-restore-' + secrets.token_hex(8)
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                     0o600, dir_fd=directory)
        try:
            with os.fdopen(fd, 'wb', closefd=False) as fh:
                fh.write(data)
                fh.flush()
                os.fsync(fd)
            os.fchown(fd, owner.st_uid, owner.st_gid)
            os.fchmod(fd, mode)
        finally:
            os.close(fd)
        try:
            os.replace(temporary, name, src_dir_fd=directory, dst_dir_fd=directory)
        except Exception:
            os.unlink(temporary, dir_fd=directory)
            raise


def apply(group, files):
    source, _ = GROUPS[group]
    if source.is_symlink() or not source.is_dir():
        raise RuntimeError('Unsafe source directory.')
    old = {name for name, _, _ in inventory(source)}
    for name in old:
        if name not in files:
            safe_unlink(source, name)
    for name, (data, mode) in files.items():
        safe_write(source, name, data, mode)


def systemctl(verb, units):
    result = subprocess.run(['/usr/bin/systemctl', verb, *units], timeout=300,
                            capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(f'systemctl {verb}: {(result.stderr or result.stdout).strip()[:300]}')


def ready(group):
    if group == 'web':
        for _ in range(20):
            try:
                with urlopen('http://127.0.0.1:8080/health', timeout=1) as response:
                    if response.status == 200:
                        return
            except Exception:
                pass
            time.sleep(1)
        raise RuntimeError('Web health endpoint did not recover.')
    host = socket.gethostname()
    match = re.fullmatch(r'team(10|[1-9])', host)
    if not match:
        raise RuntimeError('Unknown team hostname; cannot verify service port.')
    team_ip = f'10.90.0.{10 + int(match.group(1))}'
    ports = {'curveball': (9011,), 'padding_oracle': (9012,),
             'rsa_broadcast': (9013,), 'pwnrev': (31337, 31338, 31339, 9021)}[group]
    for _ in range(20):
        try:
            for port in ports:
                with socket.create_connection((team_ip, port), timeout=1):
                    pass
            return
        except OSError:
            time.sleep(1)
    raise RuntimeError(f'Service ports {ports} did not recover.')


def audit(group, requested, before, outcome):
    row = {'at': datetime.now(timezone.utc).isoformat(), 'group': group,
           'requested': requested, 'before': before, 'outcome': outcome}
    with (ROOT / 'restore-audit.jsonl').open('a', encoding='utf-8') as fh:
        fh.write(json.dumps(row, separators=(',', ':')) + '\n')
    os.chmod(ROOT / 'restore-audit.jsonl', 0o600)


def restore(group, version):
    target = load_archive(group, version)
    before = snapshot(group)['id']
    backup = load_archive(group, before)
    _, units = GROUPS[group]
    outcome = 'failed'
    try:
        systemctl('stop', units)
        apply(group, target)
        systemctl('start', units)
        for unit in units:
            systemctl('is-active', (unit,))
        ready(group)
        outcome = 'restored'
    except Exception:
        try:
            apply(group, backup)
            systemctl('start', units)
            outcome = 'rolled-back-after-failure'
        except Exception as rollback_error:
            outcome = f'rollback-failed:{type(rollback_error).__name__}'
        raise
    finally:
        audit(group, version, before, outcome)
    return {'group': group, 'restored': version, 'previous': before, 'outcome': outcome}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('list', 'snapshot', 'restore', 'watch', 'export', 'import'))
    parser.add_argument('group', nargs='?', choices=tuple(GROUPS))
    parser.add_argument('version', nargs='?')
    args = parser.parse_args()
    require_root()
    if args.action == 'watch':
        if args.group or args.version:
            parser.error('watch takes no group/version')
        while True:
            with locked():
                for group in GROUPS:
                    try:
                        snapshot(group)
                    except Exception as exc:
                        print(f'{group}: {type(exc).__name__}: {exc}', file=sys.stderr, flush=True)
            time.sleep(15)
    if not args.group:
        parser.error('group required')
    with locked():
        if args.action == 'list':
            result = {'group': args.group, 'versions': read_index(args.group)}
        elif args.action == 'snapshot':
            result = snapshot(args.group)
        elif args.action == 'export':
            if not args.version:
                parser.error('version required')
            load_archive(args.group, args.version)
            sys.stdout.buffer.write((storage(args.group) / f'{args.version}.zip').read_bytes())
            return
        elif args.action == 'import':
            if not args.version:
                parser.error('version required')
            result = import_version(args.group, args.version, sys.stdin.buffer.read(MAX_ARCHIVE_BYTES + 1))
        else:
            if not args.version:
                parser.error('version required')
            result = restore(args.group, args.version)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(json.dumps({'error': f'{type(exc).__name__}: {exc}'}), file=sys.stderr)
        raise SystemExit(1)
