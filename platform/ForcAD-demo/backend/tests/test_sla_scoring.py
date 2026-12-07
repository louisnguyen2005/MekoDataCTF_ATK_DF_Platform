import importlib.util
import pathlib
import sys
import unittest
from decimal import Decimal

STORAGE_DIR = pathlib.Path(__file__).resolve().parents[1] / 'lib' / 'storage'


def _load_module(name):
    spec = importlib.util.spec_from_file_location(name, STORAGE_DIR / f'{name.split(".")[-1]}.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


scoring = _load_module('lib.storage.scoring')
round_schedule = _load_module('lib.storage.round_schedule')
lab_profile = _load_module('lib.storage.lab_profile')


class SlaScoringTests(unittest.TestCase):
    def test_tick_sla_points_deducts_0_01_per_failed_check(self):
        self.assertEqual(scoring.tick_sla_points(0), Decimal('0.10'))
        self.assertEqual(scoring.tick_sla_points(1), Decimal('0.09'))
        self.assertEqual(scoring.tick_sla_points(3), Decimal('0.07'))
        self.assertEqual(scoring.tick_sla_points(9), Decimal('0.01'))
        self.assertEqual(scoring.tick_sla_points(10), Decimal('0.00'))
        self.assertEqual(scoring.tick_sla_points(15), Decimal('0.00'))

    def test_default_timing_allows_nine_subchecks_plus_final_check(self):
        timing = round_schedule.validate_timing(round_schedule.DEFAULT_TIMING)
        self.assertEqual(timing['tick_seconds'], 300)
        self.assertEqual(timing['checker_seconds'], 30)
        for lab_name in ('full_rounds', 'full_rounds_crypto'):
            profile = lab_profile.for_slot(lab_name, 1)
            self.assertEqual(profile['round_time'], 300)
            self.assertEqual(profile['check_seconds'], 30)
            self.assertEqual(profile['probe_seconds'], 30)
            running_window = profile['round_time'] - profile['check_seconds']
            subchecks = len(range(0, running_window, profile['probe_seconds']))
            self.assertEqual(subchecks + 1, 10)

    def test_flag_scores_uses_cumulative_sla(self):
        rows = [
            {'team_id': 1, 'name': 'team1', 'attack_raw': 60, 'defense_raw': 0, 'sla': Decimal('1.00')},
            {'team_id': 2, 'name': 'team2', 'attack_raw': 60, 'defense_raw': 0, 'sla': Decimal('0.99')},
        ]
        ranked = scoring.flag_scores(rows)
        self.assertEqual(ranked[0]['name'], 'team1')
        self.assertAlmostEqual(ranked[0]['total'], 2460.0)
        self.assertAlmostEqual(ranked[1]['total'], 2460.0 * 0.99)


if __name__ == '__main__':
    unittest.main()
