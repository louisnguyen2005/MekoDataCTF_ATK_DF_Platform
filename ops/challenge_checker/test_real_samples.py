"""Opt-in HTTP integration against the two packaged Web/Crypto sample services."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch
from urllib.request import urlopen

import cli

REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('sample_runner', REPO / 'platform/ForcAD-demo/checkers/dynamic/runner.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
KEY = os.environ.get('MEKO_TEST_CHECKER_KEY', 'sample-checker-key-1234567890123456')


def wait_for_health(port, challenge, host='127.0.0.1'):
    deadline = time.monotonic() + 15
    last_error = None
    while time.monotonic() < deadline:
        try:
            with urlopen(f'http://{host}:{port}/health', timeout=2) as response:
                if json.load(response).get('challenge') == challenge:
                    return
        except Exception as error:
            last_error = error
        time.sleep(.2)
    raise AssertionError(f'{challenge} did not become healthy: {type(last_error).__name__}')


@unittest.skipUnless(os.environ.get('MEKO_TEST_SAMPLE_SERVICES') == '1', 'sample service containers not requested')
class RealSampleTests(unittest.TestCase):
    def test_web_and_crypto_check_put_get(self):
        endpoints = [value for value in os.environ.get('MEKO_TEST_ENDPOINTS', '127.0.0.1').split(',') if value]
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            root, store = base / 'checker', base / 'store'
            store.mkdir()
            db_path = base / 'catalog.sqlite'
            with sqlite3.connect(db_path) as db:
                db.execute('CREATE TABLE catalog_versions(challenge_id TEXT,version TEXT,digest TEXT)')
                db.execute('CREATE TABLE catalog_events(id INTEGER PRIMARY KEY,challenge_id TEXT,action TEXT,actor TEXT,detail TEXT)')
                for challenge in ('web.ssti.vault', 'crypto.rsa.broadcast'):
                    data = (REPO / 'outputs/challenge-samples' / f'{challenge}-1.0.0.meko.gz').read_bytes()
                    digest = hashlib.sha256(data).hexdigest()
                    (store / digest).write_bytes(data)
                    db.execute('INSERT INTO catalog_versions VALUES(?,?,?)', (challenge, '1.0.0', digest))
            with patch.object(runner, 'ROOT', root):
                ports = {
                    'web.ssti.vault': int(os.environ.get('MEKO_TEST_WEB_PORT', '18080')),
                    'crypto.rsa.broadcast': int(os.environ.get('MEKO_TEST_CRYPTO_PORT', '18091')),
                }
                for challenge in ('web.ssti.vault', 'crypto.rsa.broadcast'):
                    port = ports[challenge]
                    for endpoint in endpoints:
                        wait_for_health(port, challenge, endpoint)
                    cli.stage(db_path, store, root, challenge, '1.0.0', KEY, port, 'integration-admin')
                    cli.select(db_path, root, challenge, '1.0.0', 'integration-admin')
                    for team_index, endpoint in enumerate(endpoints, start=1):
                        self.assertEqual(runner.dispatch(challenge, ['check', endpoint])[0], 101)
                        previous = None
                        for tick in (1, 2):
                            flag = f'MEKO{{{challenge}-team{team_index}-{tick}}}'
                            context = json.dumps({'seed': 'test', 'tick': tick, 'epoch': 987654,
                                                  'challenge_id': challenge})
                            status, _, locator = runner.dispatch(challenge, ['put', endpoint, context, flag, '1'])
                            self.assertEqual(status, 101)
                            self.assertEqual(runner.dispatch(challenge, ['get', endpoint, locator, flag, '1'])[0], 101)
                            if previous:
                                self.assertEqual(runner.dispatch(challenge, ['get', endpoint, *previous, '1'])[0], 101)
                            previous = (locator, flag)


if __name__ == '__main__':
    unittest.main()
