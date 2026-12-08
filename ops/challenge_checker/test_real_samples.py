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
KEY = 'sample-checker-key-1234567890123456'


def wait_for_health(port, challenge):
    deadline = time.monotonic() + 15
    last_error = None
    while time.monotonic() < deadline:
        try:
            with urlopen(f'http://127.0.0.1:{port}/health', timeout=2) as response:
                if json.load(response).get('challenge') == challenge:
                    return
        except Exception as error:
            last_error = error
        time.sleep(.2)
    raise AssertionError(f'{challenge} did not become healthy: {type(last_error).__name__}')


@unittest.skipUnless(os.environ.get('MEKO_TEST_SAMPLE_SERVICES') == '1', 'sample service containers not requested')
class RealSampleTests(unittest.TestCase):
    def test_web_and_crypto_check_put_get(self):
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
                for challenge, port in (('web.ssti.vault', 18080), ('crypto.rsa.broadcast', 18091)):
                    wait_for_health(port, challenge)
                    cli.stage(db_path, store, root, challenge, '1.0.0', KEY, port, 'integration-admin')
                    cli.select(db_path, root, challenge, '1.0.0', 'integration-admin')
                    self.assertEqual(runner.dispatch(challenge, ['check', '127.0.0.1'])[0], 101)
                    previous = None
                    for tick in (1, 2):
                        flag = f'MEKO{{{challenge}-{tick}}}'
                        context = json.dumps({'seed': 'test', 'tick': tick, 'epoch': 987654,
                                              'challenge_id': challenge})
                        status, _, locator = runner.dispatch(challenge, ['put', '127.0.0.1', context, flag, '1'])
                        self.assertEqual(status, 101)
                        self.assertEqual(runner.dispatch(challenge, ['get', '127.0.0.1', locator, flag, '1'])[0], 101)
                        if previous:
                            self.assertEqual(runner.dispatch(challenge, ['get', '127.0.0.1', *previous, '1'])[0], 101)
                        previous = (locator, flag)


if __name__ == '__main__':
    unittest.main()
