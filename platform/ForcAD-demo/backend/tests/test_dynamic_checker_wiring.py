import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from lib.storage import competition, dynamic_challenges, lab_profile


class DynamicCheckerWiringTests(unittest.TestCase):
    def test_active_checker_enters_task_specs_and_slot_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'registry.json').write_text(json.dumps({
                'schema_version': 1, 'challenges': {
                    'web.sample': {'lab': 'full_rounds', 'active_version': '1.0.0', 'versions': {
                        '1.0.0': {'digest': 'a' * 64,
                                  'checker_sha256': 'b' * 64,
                                  'checker': 'releases/web.sample/1.0.0/' + 'a' * 64 + '/checker.py',
                                  'secret': 'private/web.sample/1.0.0.json'}}}}}), encoding='utf8')
            with patch.object(dynamic_challenges, 'ROOT', root):
                web = lab_profile.get('full_rounds')
                crypto = lab_profile.get('full_rounds_crypto')
                path = '/checkers/dynamic/launchers/web.sample.py'
                self.assertIn(path, competition._checker_paths(web))
                self.assertIn(path, dynamic_challenges.all_paths_for_settings(web))
                self.assertIn(('full_rounds/web.sample', path), competition._checker_specs(web))
                self.assertNotIn(path, competition._checker_paths(crypto))
                self.assertEqual(dynamic_challenges.id_for_path(path), 'web.sample')
                self.assertIsNone(dynamic_challenges.id_for_path('/checkers/full_rounds/web.py'))


if __name__ == '__main__':
    unittest.main()
