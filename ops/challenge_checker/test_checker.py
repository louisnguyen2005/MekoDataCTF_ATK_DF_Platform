import base64
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


cli = module('challenge_checker_cli', HERE / 'cli.py')
runner = module('dynamic_runner', PROJECT / 'platform/ForcAD-demo/checkers/dynamic/runner.py')
registry = module('dynamic_registry', PROJECT / 'platform/ForcAD-demo/backend/lib/storage/dynamic_challenges.py')

CHECKER = b'''import hashlib,json,sys
action,ip = sys.argv[1:3]
if action == 'check':
 print('OK'); sys.exit(101)
locator, flag, vuln = sys.argv[3:]
if action == 'put':
 print(json.dumps({'value': hashlib.sha256(flag.encode()).hexdigest()}),file=sys.stderr)
 print('OK'); sys.exit(101)
if json.loads(locator).get('value') == hashlib.sha256(flag.encode()).hexdigest():
 print('OK'); sys.exit(101)
sys.exit(102)
'''


class DynamicCheckerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.base.chmod(0o755)
        self.root = self.base / 'dynamic'
        self.store = self.base / 'store'
        self.store.mkdir()
        self.db = self.base / 'catalog.db'
        with sqlite3.connect(self.db) as db:
            db.execute('CREATE TABLE catalog_versions(challenge_id TEXT,version TEXT,digest TEXT)')
            db.execute('CREATE TABLE catalog_events(id INTEGER PRIMARY KEY,challenge_id TEXT,action TEXT,actor TEXT,detail TEXT)')
            for version in ('1.0.0', '2.0.0'):
                manifest = {'id': 'web.sample', 'version': version, 'category': 'web', 'service_id': 'web',
                            'configuration': 'config/deployment.json',
                            'checker': {'available': True, 'entrypoint': 'checker/checker.py'}}
                files = {'manifest.json': json.dumps(manifest).encode(),
                         'service/app.py': b'pass\n', 'checker/checker.py': CHECKER,
                         'config/deployment.json': json.dumps({'challenge_id': 'web.sample', 'service_id': 'web'}).encode()}
                raw = json.dumps({'format': 'meko-challenge-package-v1', 'manifest': manifest,
                                  'entries': [[key, base64.b64encode(value).decode()] for key, value in files.items()]}).encode()
                package = gzip.compress(raw, mtime=0)
                digest = hashlib.sha256(package).hexdigest()
                (self.store / digest).write_bytes(package)
                db.execute('INSERT INTO catalog_versions VALUES(?,?,?)', ('web.sample', version, digest))
        self.patch_root = patch.object(runner, 'ROOT', self.root)
        self.patch_registry = patch.object(registry, 'ROOT', self.root)
        self.patch_root.start()
        self.patch_registry.start()

    def tearDown(self):
        self.patch_root.stop()
        self.patch_registry.stop()
        self.tmp.cleanup()

    def stage(self, version):
        return cli.stage(self.db, self.store, self.root, 'web.sample', version, 's' * 32, 8080, 'admin-7')

    def test_stage_register_put_get_version_pin_and_deactivate(self):
        self.stage('1.0.0')
        self.stage('2.0.0')
        self.assertEqual((self.root / 'private/web.sample/1.0.0.json').stat().st_mode & 0o777, 0o600)
        cli.select(self.db, self.root, 'web.sample', '1.0.0', 'admin-7')
        command = subprocess.run([str(self.root / 'launchers/web.sample.py'), 'check', '10.0.0.1'],
                                 env={**os.environ, 'MEKO_DYNAMIC_CHECKER_ROOT': str(self.root)},
                                 capture_output=True, check=False)
        self.assertEqual(command.returncode, 101)
        settings = {'prefix': '/checkers/full_rounds/'}
        self.assertEqual(registry.paths_for_settings(settings), ['/checkers/dynamic/launchers/web.sample.py'])
        context = json.dumps({'seed': 'seed', 'tick': 3, 'epoch': 123456, 'challenge_id': 'web.sample'})
        status, _, envelope = runner.dispatch('web.sample', ['put', '10.0.0.1', context, 'FLAG_A', '1'])
        self.assertEqual(status, 101)
        self.assertEqual(json.loads(envelope)['version'], '1.0.0')
        self.assertNotIn('FLAG_A', envelope)
        cli.select(self.db, self.root, 'web.sample', '2.0.0', 'admin-7')
        self.assertEqual(runner.dispatch('web.sample', ['get', '10.0.0.1', envelope, 'FLAG_A', '1'])[0], 101)
        with self.assertRaisesRegex(ValueError, 'context mismatch'):
            runner.dispatch('web.sample', ['get', '10.0.0.2', envelope, 'FLAG_A', '1'])
        with self.assertRaisesRegex(ValueError, 'context mismatch'):
            runner.dispatch('web.sample', ['get', '10.0.0.1', envelope, 'FLAG_B', '1'])
        stale = json.loads(envelope)
        stale['tick'] = 4
        with self.assertRaisesRegex(ValueError, 'signature mismatch'):
            runner.dispatch('web.sample', ['get', '10.0.0.1', json.dumps(stale), 'FLAG_A', '1'])
        stale['tick'] = 3
        stale['version'] = '2.0.0'
        with self.assertRaisesRegex(ValueError, 'release mismatch'):
            runner.dispatch('web.sample', ['get', '10.0.0.1', json.dumps(stale), 'FLAG_A', '1'])
        cli.select(self.db, self.root, 'web.sample', None, 'admin-7')
        with sqlite3.connect(self.db) as db:
            events = db.execute('SELECT action,actor,detail FROM catalog_events ORDER BY id').fetchall()
        self.assertEqual([row[0] for row in events], ['checker_stage', 'checker_stage', 'checker_select', 'checker_select', 'checker_deactivate'])
        self.assertEqual(events[2][1], 'admin-7')
        self.assertNotIn('s' * 32, json.dumps(events))
        self.assertEqual(registry.paths_for_settings(settings), [])

    def test_tamper_and_missing_checker_rejected(self):
        release = self.stage('1.0.0')
        cli.select(self.db, self.root, 'web.sample', '1.0.0', 'admin-7')
        (self.root / release['checker']).write_bytes(b'bad')
        with self.assertRaisesRegex(ValueError, 'integrity failure'):
            runner.dispatch('web.sample', ['check', '10.0.0.1'])
        (self.root / release['checker']).write_bytes(CHECKER)
        with self.assertRaisesRegex(ValueError, 'missing flag placement context'):
            runner.dispatch('web.sample', ['put', '10.0.0.1', '{}', 'FLAG', '1'])

    def test_catalog_tamper_rejected(self):
        with sqlite3.connect(self.db) as db:
            digest = db.execute('SELECT digest FROM catalog_versions LIMIT 1').fetchone()[0]
        (self.store / digest).write_bytes(b'corrupt')
        with self.assertRaisesRegex(ValueError, 'integrity failure'):
            self.stage('1.0.0')

    def test_key_rotation_requires_new_version(self):
        self.stage('1.0.0')
        with self.assertRaisesRegex(ValueError, 'immutable'):
            cli.stage(self.db, self.store, self.root, 'web.sample', '1.0.0', 'z' * 32, 8080, 'admin-7')

    def test_checker_environment_and_output_are_bounded(self):
        checker = self.base / 'probe.py'
        checker.write_text("import os,sys\nprint(os.getenv('POSTGRES_PASSWORD','absent'))\nsys.exit(101)\n")
        with patch.dict(os.environ, {'POSTGRES_PASSWORD': 'must-not-leak'}):
            result = runner.invoke(checker, {'checker_key': 's' * 32, 'port': 8080},
                                   'web.sample', ['check', '127.0.0.1'])
        self.assertEqual(result.stdout.strip(), b'absent')
        checker.write_text("import sys\nsys.stdout.write('x'*20000)\nsys.exit(101)\n")
        with self.assertRaisesRegex(ValueError, 'output limit'):
            runner.invoke(checker, {'checker_key': 's' * 32, 'port': 8080},
                          'web.sample', ['check', '127.0.0.1'])

    def test_release_symlink_is_rejected(self):
        release = self.stage('1.0.0')
        cli.select(self.db, self.root, 'web.sample', '1.0.0', 'admin-7')
        parent = self.root / 'releases/web.sample'
        moved = self.root / 'releases/web.sample.saved'
        parent.rename(moved)
        parent.symlink_to(moved, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'unsafe checker path'):
            runner.dispatch('web.sample', ['check', '127.0.0.1'])

    def test_checker_timeout_kills_process(self):
        checker = self.base / 'slow.py'
        checker.write_text('import time\ntime.sleep(30)\n')
        with patch.object(runner, 'CHECKER_TIMEOUT_SECONDS', 0.15):
            with self.assertRaises(__import__('subprocess').TimeoutExpired):
                runner.invoke(checker, {'checker_key': 's' * 32, 'port': 8080},
                              'web.sample', ['check', '127.0.0.1'])


if __name__ == '__main__':
    unittest.main()
