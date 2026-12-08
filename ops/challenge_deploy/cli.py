#!/usr/bin/env python3
"""Versioned team-VM package deployment; local simulation by default."""

import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from inventory import secure_config, validate

REPO = Path(__file__).resolve().parents[2]
WEBSITE = REPO / 'platform/MekoDataCTF_Website'
AGENT = Path(__file__).with_name('agent.py')
ID = re.compile(r'^[a-z0-9]+(?:[._-][a-z0-9]+)*$')
VERSION = re.compile(r'^[0-9]+\.[0-9]+\.[0-9]+(?:-[a-zA-Z0-9.-]+)?$')
TARGET = re.compile(r'^team(?:[1-9]|10)$')


class LocalTransport:
    def __init__(self, root):
        self.root = Path(root).resolve()

    def call(self, target, action, challenge, version=None, digest=None, package=None):
        vm = self.root / target
        env = {**os.environ, 'MEKO_CHALLENGE_RELEASE_ROOT': str(vm / 'releases')}
        args = [sys.executable, str(AGENT), action, challenge]
        if version:
            args.extend([version, digest])
        return invoke(args, env=env, package=package)


class SSHTransport:
    def __init__(self, config, known_hosts, key, targets):
        self.config = secure_config(config, known_hosts, key, targets)

    def close(self):
        shutil.rmtree(self.config.parent)

    def call(self, target, action, challenge, version=None, digest=None, package=None):
        args = ['ssh', '-F', str(self.config), '-o', 'ConnectTimeout=8', '-o', 'ServerAliveInterval=5',
                '-o', 'ServerAliveCountMax=1', target, 'sudo', '-n', '/usr/local/sbin/meko-challenge-agent', action, challenge]
        if version:
            args.extend([version, digest])
        return invoke(args, package=package)


def invoke(args, *, env=None, package=None):
    result = subprocess.run(args, input=package or b'', stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            env=env, timeout=90, check=False)
    if result.returncode:
        detail = result.stderr.decode('utf8', 'replace').strip()[-400:]
        raise RuntimeError(detail or f'agent exited {result.returncode}')
    try:
        response = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError('invalid agent response') from exc
    if not response.get('ok'):
        raise RuntimeError(str(response.get('error', 'agent rejected operation')))
    return response


def package_for(db, store, challenge, version):
    if not ID.fullmatch(challenge) or not VERSION.fullmatch(version or ''):
        raise ValueError('invalid challenge ID/version')
    row = db.execute('SELECT digest FROM catalog_versions WHERE challenge_id=? AND version=?', (challenge, version)).fetchone()
    if not row:
        raise ValueError('challenge version missing from catalog')
    digest = row[0]
    file = Path(store) / digest
    if not re.fullmatch(r'[0-9a-f]{64}', digest) or file.is_symlink() or not file.is_file():
        raise ValueError('immutable package missing or unsafe')
    data = file.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError('immutable package integrity failure')
    return digest, data


def record_start(db, challenge, action, actor, version, targets):
    with db:
        cursor = db.execute('INSERT INTO catalog_events(challenge_id,action,actor,detail) VALUES (?,?,?,?)',
                            (challenge, 'vm_' + action, actor, json.dumps({'version': version, 'targets': targets})))
        event_id = cursor.lastrowid
        db.executemany('INSERT INTO catalog_vm_results(event_id,challenge_id,target,status,detail) VALUES (?,?,?,?,?)',
                       [(event_id, challenge, target, 'pending', 'queued') for target in targets])
    return event_id


def record_result(db, event_id, target, status, detail):
    with db:
        db.execute('UPDATE catalog_vm_results SET status=?,detail=? WHERE event_id=? AND target=?',
                   (status, detail[:400], event_id, target))


@contextmanager
def deployment_lock(db, challenge):
    db_file = db.execute('PRAGMA database_list').fetchone()[2]
    directory = Path(db_file).parent / 'challenge-deploy-locks'
    directory.mkdir(mode=0o700, exist_ok=True)
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError('unsafe deployment lock directory')
    lockfile = directory / (challenge + '.lock')
    fd = os.open(lockfile, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError('another deployment is running for this challenge') from exc
        yield
    finally:
        os.close(fd)


def execute(db, transport, action, challenge, targets, *, version=None, store=None, actor='operator'):
    if not ID.fullmatch(challenge):
        raise ValueError('invalid challenge ID')
    with deployment_lock(db, challenge):
        return _execute_unlocked(db, transport, action, challenge, targets,
                                 version=version, store=store, actor=actor)


def _execute_unlocked(db, transport, action, challenge, targets, *, version=None, store=None, actor='operator'):
    if action not in ('apply', 'remove', 'restore', 'rollback') or not ID.fullmatch(challenge):
        raise ValueError('invalid deployment action or challenge ID')
    if not targets or len(targets) > 10 or any(not TARGET.fullmatch(target) for target in targets) or len(set(targets)) != len(targets):
        raise ValueError('invalid target list')
    if not db.execute('SELECT 1 FROM catalog_challenges WHERE id=?', (challenge,)).fetchone():
        raise ValueError('challenge missing from catalog')
    db.execute('''CREATE TABLE IF NOT EXISTS catalog_vm_results (
        event_id INTEGER NOT NULL REFERENCES catalog_events(id),
        challenge_id TEXT NOT NULL REFERENCES catalog_challenges(id),
        target TEXT NOT NULL, status TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '',
        PRIMARY KEY (event_id,target))''')
    digest = data = None
    if action in ('apply', 'restore'):
        digest, data = package_for(db, store, challenge, version)
    event_id = record_start(db, challenge, action, actor, version, targets)
    def apply_target(target):
        before = None
        before_read = False
        changed = False
        try:
            before = transport.call(target, 'status', challenge).get('current')
            before_read = True
            response = transport.call(target, action, challenge, version, digest, data)
            changed = bool(response.get('changed'))
            after = transport.call(target, 'status', challenge).get('current')
            if action in ('apply', 'restore') and after != {'version': version, 'digest': digest}:
                raise RuntimeError('post-apply status does not match requested release')
            if action == 'remove' and after is not None:
                raise RuntimeError('post-remove status is not empty')
            if action == 'rollback' and after != response.get('current'):
                raise RuntimeError('post-rollback status mismatch')
            status, detail = 'success', 'changed' if response.get('changed') else 'unchanged'
        except Exception as error:
            # Transport errors can contain remote stdout/stderr, including flags or keys.
            # Persist only the error class; diagnostics stay in the operator's terminal.
            status, detail = 'failed', type(error).__name__
            if before_read and action in ('apply', 'remove', 'restore'):
                try:
                    observed = transport.call(target, 'status', challenge).get('current')
                    if observed != before:
                        rolled = transport.call(target, 'rollback', challenge).get('current')
                        if rolled != before:
                            raise RuntimeError('rollback did not restore previous release')
                        status = 'rolled_back'
                except Exception as rollback_error:
                    status = 'rollback_failed'
                    detail += f'; rollback: {type(rollback_error).__name__}'
        return {'target': target, 'status': status, 'detail': detail,
                '_before': before, '_changed': changed}

    # Contact selected VMs together so a 10-team update does not add ten serial
    # SSH round trips per release step. Results are persisted in target order.
    with ThreadPoolExecutor(max_workers=min(10, len(targets))) as pool:
        results = list(pool.map(apply_target, targets))
    for row in results:
        record_result(db, event_id, row['target'], row['status'], row['detail'])
    if any(row['status'] != 'success' for row in results):
        for row in reversed(results):
            if row['status'] != 'success' or not row['_changed']:
                continue
            try:
                restored = transport.call(row['target'], 'rollback', challenge).get('current')
                if restored != row['_before']:
                    raise RuntimeError('pool rollback did not restore previous release')
                row['status'], row['detail'] = 'rolled_back', 'pool_failure_rollback'
            except Exception as error:
                row['status'], row['detail'] = 'rollback_failed', type(error).__name__
            record_result(db, event_id, row['target'], row['status'], row['detail'])
    public_results = [{key: value for key, value in row.items() if not key.startswith('_')} for row in results]
    return {'event_id': event_id, 'challenge_id': challenge, 'action': action,
            'version': version, 'digest': digest, 'results': public_results,
            'ok': all(row['status'] == 'success' for row in public_results)}


def args_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['preflight', 'plan', 'status', 'apply', 'remove', 'restore', 'rollback'])
    parser.add_argument('challenge')
    parser.add_argument('--version')
    parser.add_argument('--targets', required=True, help='Comma-separated team1..team10')
    parser.add_argument('--transport', choices=['local', 'ssh'], default='local')
    parser.add_argument('--execute', action='store_true', help='Required for a modifying action')
    parser.add_argument('--db', default=str(WEBSITE / 'data/mekodata.db'))
    parser.add_argument('--store', default=str(WEBSITE / 'data/challenge-store'))
    parser.add_argument('--local-vms', default='/tmp/meko-challenge-vms')
    parser.add_argument('--ssh-config', default=str(REPO / 'ops/pool154/management-config'))
    parser.add_argument('--known-hosts', default=str(REPO / 'ops/pool154/known-hosts'))
    parser.add_argument('--key', default=os.environ.get('CHALLENGE_SSH_KEY_FILE', ''))
    parser.add_argument('--actor', default=os.environ.get('USER', 'operator'))
    return parser


def main(argv=None):
    args = args_parser().parse_args(argv)
    targets = args.targets.split(',')
    if not ID.fullmatch(args.challenge) or any(not TARGET.fullmatch(target) for target in targets) or len(set(targets)) != len(targets):
        raise ValueError('invalid challenge or targets')
    if args.action in ('apply', 'restore') and not VERSION.fullmatch(args.version or ''):
        raise ValueError('apply/restore requires --version from catalog')
    db = sqlite3.connect(args.db, timeout=10)
    db.execute('PRAGMA foreign_keys=ON')
    transport = None
    try:
        if not db.execute('SELECT 1 FROM catalog_challenges WHERE id=?', (args.challenge,)).fetchone():
            raise ValueError('challenge missing from catalog')
        digest = None
        if args.action in ('apply', 'restore') or (args.action == 'plan' and args.version):
            digest, _ = package_for(db, args.store, args.challenge, args.version)
        if args.action == 'preflight':
            if args.transport != 'ssh' or not args.key:
                raise ValueError('preflight requires --transport ssh and --key')
            validate(args.ssh_config, args.known_hosts, args.key, targets)
            result = {'action': 'preflight', 'ok': True, 'targets': targets,
                      'host_keys_pinned': True, 'key_permissions_ok': True,
                      'note': 'Offline validation only; VM reachability not tested'}
        elif args.action == 'plan' or (args.action not in ('plan', 'status') and not args.execute):
            result = {'action': args.action, 'execute': False, 'challenge_id': args.challenge,
                      'version': args.version, 'digest': digest, 'targets': targets,
                      'note': 'No VM changes or DB event recorded'}
        else:
            if args.transport == 'ssh':
                if not args.key:
                    raise ValueError('--key or CHALLENGE_SSH_KEY_FILE required for SSH')
                validate(args.ssh_config, args.known_hosts, args.key, targets)
                transport = SSHTransport(args.ssh_config, args.known_hosts, args.key, targets)
            else:
                transport = LocalTransport(args.local_vms)
            if args.action == 'status':
                result = {'action': 'status', 'challenge_id': args.challenge,
                          'results': [{'target': target, **transport.call(target, 'status', args.challenge)} for target in targets]}
            else:
                result = execute(db, transport, args.action, args.challenge, targets,
                                 version=args.version, store=args.store, actor=args.actor)
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        return 0 if result.get('ok', True) else 2
    finally:
        if transport and hasattr(transport, 'close'):
            transport.close()
        db.close()


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, RuntimeError, OSError, sqlite3.Error, subprocess.TimeoutExpired) as exc:
        print(json.dumps({'ok': False, 'error': str(exc)}, ensure_ascii=False), file=sys.stderr)
        sys.exit(1)
