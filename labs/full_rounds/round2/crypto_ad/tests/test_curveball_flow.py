"""Verify the forged certificate unlocks a ticket, then the separate vault."""
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from service import Service
from protocol import G, N, certificate_message, pack_point


class CurveballFlow(unittest.TestCase):
    def test_certificate_then_vault_and_expiry(self):
        with tempfile.TemporaryDirectory() as directory:
            service = Service('curveball', {'data_dir': directory, 'admin_token': 'test'})
            record = 'a' * 24
            flag = 'MekoDataCTF{' + 'a' * 32 + '}'
            self.assertTrue(service.handle({'op': 'put', 'token': 'test', 'record': record, 'flag': flag, 'tick': 1})['ok'])
            h = int.from_bytes(hashlib.sha256(certificate_message(record, 'admin').encode()).digest(), 'big') % N
            # Pick R = kG and a valid r/s, then solve for the untrusted generator.
            k, s = 19, 7
            r = (G * k).x() % N
            generator = (G * (s * k % N) + service.public * ((-r) % N)) * pow(h, -1, N)
            result = service.handle({'op': 'read', 'record': record, 'role': 'admin',
                'G': pack_point(generator), 'signature': {'r': format(r, 'x'), 's': format(s, 'x')}})
            self.assertTrue(result['ok'], result)
            self.assertNotIn('flag', result)
            ticket = result['ticket']
            self.assertEqual(service.handle({'op': 'redeem', 'record': record, 'ticket': ticket})['flag'], flag)
            self.assertFalse(service.handle({'op': 'redeem', 'record': record, 'ticket': 'bad'})['ok'])
            service.handle({'op': 'put', 'token': 'test', 'record': 'b'*24, 'flag': 'MekoDataCTF{'+'b'*32+'}', 'tick': 2})
            self.assertFalse(service.handle({'op': 'redeem', 'record': record, 'ticket': ticket})['ok'])


if __name__ == '__main__':
    unittest.main()
