"""Exercise RSA through the TCP service and the actual checker agent."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from protocol import Client
from agent import run


def cube_root(n):
    lo, hi = 0, 1 << ((n.bit_length() + 2) // 3)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if mid ** 3 <= n:
            lo = mid
        else:
            hi = mid - 1
    return lo


class RsaFlow(unittest.TestCase):
    def test_checker_and_capture(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / 'config.json'
            config.write_text(json.dumps({'data_dir': tmp, 'admin_token': 'test-secret'}))
            with socket.socket() as sock:
                sock.bind(('127.0.0.1', 0))
                port = sock.getsockname()[1]
            process = subprocess.Popen([sys.executable, str(ROOT / 'service.py'), '--service',
                'rsa_broadcast', '--config', str(config), '--host', '127.0.0.1', '--port', str(port)],
                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            try:
                for _ in range(100):
                    try:
                        with socket.create_connection(('127.0.0.1', port), timeout=.1):
                            break
                    except OSError:
                        if process.poll() is not None:
                            self.fail(process.stderr.read().decode())
                        time.sleep(.05)
                settings = {'teams': {'127.0.0.1': {'token': 'test-secret', 'ports': {'rsa_broadcast': port}}}}
                common = {'task': 'rsa_broadcast', 'ip': '127.0.0.1'}
                self.assertEqual(run({**common, 'action': 'check'}, settings)['status'], 101)
                flag = 'MekoDataCTF{' + 'a' * 32 + '}'
                put = run({**common, 'action': 'put', 'key': json.dumps({'seed': 'x', 'tick': 1}), 'flag': flag}, settings)
                self.assertEqual(put['status'], 101, put)
                locator = json.loads(put['private'])
                self.assertEqual(run({**common, 'action': 'get', 'locator': put['private'], 'flag': flag}, settings)['status'], 101)
                with Client('127.0.0.1', port) as client:
                    self.assertEqual(client.call(op='get', token='wrong', record=locator['record'])['error'], 'unauthorized')
                    bundle = client.call(op='bundle', record=locator['record'])
                    ns = [int(x, 16) for x in bundle['moduli']]
                    cs = [int(x, 16) for x in bundle['ciphertexts']]
                    product = ns[0] * ns[1] * ns[2]
                    combined = sum(c * (product // n) * pow(product // n, -1, n) for n, c in zip(ns, cs)) % product
                    m = cube_root(combined)
                    self.assertEqual(m ** 3, combined)
                    self.assertEqual(m.to_bytes((m.bit_length()+7)//8, 'big').decode(), flag)
                    new_flag = 'MekoDataCTF{' + 'b' * 32 + '}'
                    self.assertTrue(client.call(op='put', token='test-secret', record='c'*24, flag=new_flag, tick=2)['ok'])
                    self.assertFalse(client.call(op='bundle', record=locator['record'])['ok'])
            finally:
                process.terminate()
                process.wait(timeout=5)
                process.stderr.close()


if __name__ == '__main__':
    unittest.main()
