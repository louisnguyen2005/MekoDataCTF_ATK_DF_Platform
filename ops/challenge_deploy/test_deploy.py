import gzip
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import agent
import cli
import inventory


def bundle(version='1.0.0', challenge='web.sample', extra=None):
    manifest = {'schema_version': 1, 'id': challenge, 'version': version, 'category': 'web',
                'service_id': 'web', 'name': 'Sample', 'configuration': 'config/deployment.json'}
    files = {'manifest.json': json.dumps(manifest).encode(),
             'service/app.py': b'print("ready")\n',
             'config/deployment.json': json.dumps({'challenge_id': challenge, 'service_id': 'web'}).encode()}
    files.update(extra or {})
    raw = json.dumps({'format': 'meko-challenge-package-v1', 'manifest': manifest,
                      'entries': [[name, __import__('base64').b64encode(value).decode()] for name, value in files.items()]}).encode()
    data = gzip.compress(raw, mtime=0)
    return hashlib.sha256(data).hexdigest(), data


def database(file, store):
    db = sqlite3.connect(file)
    db.executescript('''
        PRAGMA foreign_keys=ON;
        CREATE TABLE catalog_challenges (id TEXT PRIMARY KEY, name TEXT, category TEXT, service_id TEXT);
        CREATE TABLE catalog_versions (challenge_id TEXT, version TEXT, digest TEXT, manifest TEXT,
            PRIMARY KEY (challenge_id,version));
        CREATE TABLE catalog_events (id INTEGER PRIMARY KEY, challenge_id TEXT, action TEXT, actor TEXT,
            detail TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE catalog_vm_results (event_id INTEGER, challenge_id TEXT, target TEXT, status TEXT,
            detail TEXT, PRIMARY KEY(event_id,target));
        INSERT INTO catalog_challenges VALUES ('web.sample','Sample','web','web');
    ''')
    for version in ('1.0.0', '2.0.0'):
        digest, data = bundle(version)
        (store / digest).write_bytes(data)
        db.execute('INSERT INTO catalog_versions VALUES (?,?,?,?)', ('web.sample', version, digest, '{}'))
    db.commit()
    return db


class AgentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.patcher = patch.object(agent, 'ROOT', self.root / 'releases')
        self.patcher.start()

    def tearDown(self):
        self.patcher.stop()
        self.temp.cleanup()

    def test_idempotent_apply_remove_restore_and_rollback(self):
        first, data1 = bundle()
        second, data2 = bundle('2.0.0')
        initial = agent.run('status', 'web.sample')
        self.assertIsNone(initial['current'])
        self.assertFalse((self.root / 'releases').exists())
        self.assertTrue(agent.run('apply', 'web.sample', '1.0.0', first, data1)['changed'])
        self.assertFalse(agent.run('apply', 'web.sample', '1.0.0', first, data1)['changed'])
        self.assertEqual(agent.run('status', 'web.sample')['current']['digest'], first)
        self.assertTrue(agent.run('apply', 'web.sample', '2.0.0', second, data2)['changed'])
        self.assertEqual(agent.run('rollback', 'web.sample')['current']['digest'], first)
        self.assertTrue(agent.run('remove', 'web.sample')['changed'])
        self.assertIsNone(agent.run('status', 'web.sample')['current'])
        self.assertEqual(agent.run('rollback', 'web.sample')['current']['digest'], first)
        self.assertTrue(agent.run('restore', 'web.sample', '2.0.0', second, data2)['changed'])
        self.assertEqual(agent.run('status', 'web.sample')['current']['version'], '2.0.0')

    def test_rejects_corruption_traversal_and_cross_challenge_state(self):
        digest, data = bundle()
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            agent.run('apply', 'web.sample', '1.0.0', '0' * 64, data)
        bad, bad_data = bundle(extra={'service/../escape': b'bad'})
        with self.assertRaisesRegex(ValueError, 'unsafe package path'):
            agent.run('apply', 'web.sample', '1.0.0', bad, bad_data)
        with self.assertRaisesRegex(ValueError, 'identity mismatch'):
            agent.run('apply', 'web.other', '1.0.0', digest, data)
        self.assertIsNone(agent.run('status', 'web.sample')['current'])

    def test_first_install_can_roll_back_to_absence(self):
        digest, data = bundle()
        agent.run('apply', 'web.sample', '1.0.0', digest, data)
        self.assertIsNone(agent.run('rollback', 'web.sample')['current'])

    def test_status_detects_tampered_release(self):
        digest, data = bundle()
        agent.run('apply', 'web.sample', '1.0.0', digest, data)
        (self.root / 'releases/web.sample/releases' / digest / 'package.gz').write_bytes(b'tampered')
        with self.assertRaisesRegex(ValueError, 'digest mismatch'):
            agent.run('status', 'web.sample')


class InventoryTests(unittest.TestCase):
    def test_pinned_keys_and_restricted_config(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            config = root / 'management-config'
            config.write_text('Host bastion\n HostName 10.0.0.1\n User jump\n'
                              'Host team1\n HostName 10.0.1.1\n User deploy\n ProxyJump jump@bastion\n'
                              'Host team2\n HostName 10.0.1.2\n User deploy\n ProxyJump jump@bastion\n'
                              ' StrictHostKeyChecking no\n', encoding='utf8')
            known = root / 'known-hosts'
            known.write_text('10.0.0.1 ssh-ed25519 AAAA\n10.0.1.1 ssh-ed25519 AAAA\n10.0.1.2 ssh-ed25519 AAAA\n')
            key = root / 'identity'
            key.write_text('fixture private key')
            key.chmod(0o600)
            self.assertEqual(len(inventory.validate(config, known, key, ['team1', 'team2'])), 3)
            rendered = inventory.secure_config(config, known, key, ['team1'])
            self.assertIn('StrictHostKeyChecking yes', rendered.read_text())
            self.assertNotIn('StrictHostKeyChecking no', rendered.read_text())
            self.assertEqual(stat.S_IMODE(rendered.stat().st_mode), 0o600)
            __import__('shutil').rmtree(rendered.parent)
            known.write_text('10.0.0.1 ssh-ed25519 AAAA\n')
            with self.assertRaisesRegex(ValueError, 'not pinned'):
                inventory.validate(config, known, key, ['team1'])
            key.chmod(0o644)
            with self.assertRaisesRegex(ValueError, 'permissions'):
                inventory.validate(config, known, key, ['team1'])


class OrchestratorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.store = self.root / 'store'
        self.store.mkdir()
        self.db = database(self.root / 'site.db', self.store)
        self.transport = cli.LocalTransport(self.root / 'vms')

    def tearDown(self):
        self.db.close()
        self.temp.cleanup()

    def test_two_vm_apply_idempotent_remove_restore_and_history(self):
        targets = ['team1', 'team2']
        first = cli.execute(self.db, self.transport, 'apply', 'web.sample', targets,
                            version='1.0.0', store=self.store)
        self.assertTrue(first['ok'])
        self.assertEqual([r['status'] for r in first['results']], ['success', 'success'])
        repeated = cli.execute(self.db, self.transport, 'apply', 'web.sample', targets,
                               version='1.0.0', store=self.store)
        self.assertTrue(repeated['ok'])
        self.assertEqual(repeated['results'][0]['detail'], 'unchanged')
        self.assertTrue(cli.execute(self.db, self.transport, 'remove', 'web.sample', targets)['ok'])
        self.assertIsNone(self.transport.call('team1', 'status', 'web.sample')['current'])
        self.assertTrue(cli.execute(self.db, self.transport, 'restore', 'web.sample', targets,
                                    version='2.0.0', store=self.store)['ok'])
        self.assertEqual(self.transport.call('team1', 'status', 'web.sample')['current']['version'], '2.0.0')
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM catalog_vm_results').fetchone()[0], 8)

    def test_partial_failure_reports_per_vm_without_false_pool_success(self):
        class FailingTransport:
            def __init__(self, actual):
                self.actual = actual

            def call(self, target, action, challenge, version=None, digest=None, package=None):
                if target == 'team2' and action == 'apply':
                    raise RuntimeError('simulated network failure')
                return self.actual.call(target, action, challenge, version, digest, package)

        result = cli.execute(self.db, FailingTransport(self.transport), 'apply', 'web.sample',
                             ['team1', 'team2'], version='1.0.0', store=self.store)
        self.assertFalse(result['ok'])
        self.assertEqual([r['status'] for r in result['results']], ['rolled_back', 'failed'])
        self.assertEqual(self.db.execute('SELECT status FROM catalog_vm_results WHERE target=?', ('team2',)).fetchone()[0], 'failed')
        self.assertIsNone(self.transport.call('team1', 'status', 'web.sample')['current'])
        self.assertIsNone(self.transport.call('team2', 'status', 'web.sample')['current'])

    def test_failed_post_apply_rolls_back_changed_vm(self):
        class LostReplyTransport:
            def __init__(self, actual):
                self.actual = actual

            def call(self, target, action, challenge, version=None, digest=None, package=None):
                result = self.actual.call(target, action, challenge, version, digest, package)
                if action == 'apply':
                    raise RuntimeError('simulated lost apply reply')
                return result

        result = cli.execute(self.db, LostReplyTransport(self.transport), 'apply', 'web.sample',
                             ['team1'], version='1.0.0', store=self.store)
        self.assertFalse(result['ok'])
        self.assertEqual(result['results'][0]['status'], 'rolled_back')
        self.assertIsNone(self.transport.call('team1', 'status', 'web.sample')['current'])

    def test_concurrent_job_is_rejected_before_vm_or_db_change(self):
        with cli.deployment_lock(self.db, 'web.sample'):
            with self.assertRaisesRegex(RuntimeError, 'another deployment'):
                cli.execute(self.db, self.transport, 'apply', 'web.sample', ['team1'],
                            version='1.0.0', store=self.store)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM catalog_events').fetchone()[0], 0)
        self.assertIsNone(self.transport.call('team1', 'status', 'web.sample')['current'])

    def test_pool_rollback_failure_is_reported_per_vm(self):
        class BrokenRollback:
            def __init__(self, actual):
                self.actual = actual

            def call(self, target, action, challenge, version=None, digest=None, package=None):
                if target == 'team2' and action == 'apply':
                    raise RuntimeError('team2 unavailable')
                if target == 'team1' and action == 'rollback':
                    raise RuntimeError('team1 rollback unavailable')
                return self.actual.call(target, action, challenge, version, digest, package)

        result = cli.execute(self.db, BrokenRollback(self.transport), 'apply', 'web.sample',
                             ['team1', 'team2'], version='1.0.0', store=self.store)
        self.assertFalse(result['ok'])
        self.assertEqual([r['status'] for r in result['results']], ['rollback_failed', 'failed'])
        self.assertEqual(self.db.execute('SELECT status FROM catalog_vm_results WHERE target=?', ('team1',)).fetchone()[0], 'rollback_failed')

    def test_remote_error_cannot_leak_flag_or_key_into_audit(self):
        class LeakyTransport:
            def call(self, target, action, challenge, version=None, digest=None, package=None):
                if action == 'status':
                    return {'current': None}
                raise RuntimeError('FLAG{secret} CHECKER_KEY=top-secret')

        result = cli.execute(self.db, LeakyTransport(), 'apply', 'web.sample', ['team1'],
                             version='1.0.0', store=self.store, actor='admin-7')
        self.assertFalse(result['ok'])
        self.assertEqual(result['results'][0]['detail'], 'RuntimeError')
        recorded = self.db.execute('SELECT e.actor,e.detail,r.target,r.status,r.detail '
                                   'FROM catalog_events e JOIN catalog_vm_results r ON r.event_id=e.id').fetchone()
        self.assertEqual(recorded[0], 'admin-7')
        self.assertEqual(recorded[2:4], ('team1', 'failed'))
        self.assertNotIn('FLAG{secret}', str(recorded))
        self.assertNotIn('top-secret', str(recorded))

    def test_ten_target_pool_records_failure_and_rolls_back_every_changed_vm(self):
        class IntermittentNetwork:
            def __init__(self, actual):
                self.actual = actual
                self.active = 0
                self.max_active = 0
                self.lock = threading.Lock()

            def call(self, target, action, challenge, version=None, digest=None, package=None):
                if target == 'team7' and action == 'apply':
                    raise TimeoutError('simulated SSH timeout')
                if action == 'apply':
                    with self.lock:
                        self.active += 1
                        self.max_active = max(self.max_active, self.active)
                    try:
                        time.sleep(.03)
                        return self.actual.call(target, action, challenge, version, digest, package)
                    finally:
                        with self.lock:
                            self.active -= 1
                return self.actual.call(target, action, challenge, version, digest, package)

        targets = [f'team{i}' for i in range(1, 11)]
        network = IntermittentNetwork(self.transport)
        result = cli.execute(self.db, network, 'apply', 'web.sample', targets,
                             version='1.0.0', store=self.store, actor='admin-10')
        self.assertFalse(result['ok'])
        self.assertEqual(len(result['results']), 10)
        self.assertGreater(network.max_active, 1)
        self.assertEqual([row['status'] for row in result['results']].count('failed'), 1)
        self.assertEqual([row['status'] for row in result['results']].count('rolled_back'), 9)
        self.assertTrue(all(self.transport.call(team, 'status', 'web.sample')['current'] is None for team in targets))
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM catalog_vm_results').fetchone()[0], 10)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM catalog_vm_results WHERE status="rolled_back"').fetchone()[0], 9)


if __name__ == '__main__':
    unittest.main()
