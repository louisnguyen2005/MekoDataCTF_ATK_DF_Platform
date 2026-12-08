#!/usr/bin/env python3
"""Run inside the matching gallery image: check all HTTP variants and two ticks."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

root = Path('/library')
category = sys.argv[1]
directory = root / ('web_extended' if category == 'web' else 'crypto_suite')
catalog = json.loads((root / 'catalog.json').read_text())
ids = [x['id'] for x in catalog['new_challenges'] if x['service'] == category]
port = 18080 if category == 'web' else 18091
key = 'local-checker-key-12345678901234567890'

for challenge in ids:
    with tempfile.TemporaryDirectory() as data:
        env = {**os.environ, 'CHALLENGE_ID': challenge, 'PORT': str(port),
               'CHALLENGE_PORT': str(port), 'CHECKER_KEY': key,
               'TEAM_KEY': 'local-team-key-1234567890',
               'CHALLENGE_DB': data + '/data.sqlite', 'ACTIVE_FLAG_FILE': data + '/flag',
               'CRYPTO_MATERIAL': data + '/material.json', 'NO_PROXY': '*'}
        service = subprocess.Popen([sys.executable, str(directory / 'service.py')], env=env,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(200):
                if service.poll() is not None:
                    raise RuntimeError(f'{challenge}: service exited')
                try:
                    with urlopen(f'http://127.0.0.1:{port}/health', timeout=1):
                        break
                except OSError:
                    time.sleep(.1)
            else:
                raise RuntimeError(f'{challenge}: service did not start')

            def check(*args):
                result = subprocess.run([sys.executable, str(directory / 'checker.py'), *args],
                                        env=env, capture_output=True, text=True, timeout=15)
                if result.returncode != 101:
                    raise RuntimeError(f'{challenge} {args[0]}: exit {result.returncode}: {result.stderr}')
                return result.stderr.strip()

            check('check', '127.0.0.1')
            prior = []
            for tick in (1, 2):
                flag = f'MEKO{{team2_tick{tick}_test}}'
                locator = check('put', '127.0.0.1', '{}', flag, '1')
                prior.append((locator, flag))
                for saved, expected in prior:
                    check('get', '127.0.0.1', saved, expected, '1')
            print(challenge + ': CHECK PUT GET x2 passed', flush=True)
        finally:
            service.terminate()
            service.wait(timeout=5)
