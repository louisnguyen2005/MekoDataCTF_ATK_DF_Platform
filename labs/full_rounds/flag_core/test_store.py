import tempfile
import unittest
from pathlib import Path
from store import FlagStore


class FlagStoreTest(unittest.TestCase):
    def test_isolation_retries_and_expiration(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'flags.db'
            store = FlagStore(path, 'checker-token')
            flag = 'MekoDataCTF{' + 'a' * 32 + '}'
            record = 'b' * 24
            for name in ('web', 'pwn', 'rev', 'crypto', 'blockchain'):
                store.put('checker-token', name, record, flag, 4)
                store.put('checker-token', name, record, flag, 4)
                self.assertEqual(store.get('checker-token', name, record), flag)
            with self.assertRaises(PermissionError):
                store.get('wrong', 'web', record)
            with self.assertRaises(ValueError):
                store.put('checker-token', 'web', record, 'MekoDataCTF{' + 'c' * 32 + '}', 4)
            store.prune('checker-token', 'web', 5)
            self.assertIsNone(store.get('checker-token', 'web', record))
            self.assertEqual(FlagStore(path, 'checker-token').get('checker-token', 'pwn', record), flag)
            with self.assertRaises(ValueError):
                store.put('checker-token', 'web', record, flag, 4)


if __name__ == '__main__':
    unittest.main()
