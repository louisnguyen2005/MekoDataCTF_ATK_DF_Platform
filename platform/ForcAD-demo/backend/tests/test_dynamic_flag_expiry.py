"""Expiry checks must reject the prior tick before dynamic score recording."""
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from lib.helpers.exceptions import FlagExceptionEnum
from lib.storage import attacks, competition


class DynamicFlagExpiryTests(unittest.TestCase):
    def test_prior_tick_flag_is_rejected_before_dynamic_record_attack(self):
        stale_flag = SimpleNamespace(id=21, team_id=1, task_id=11, round=1)
        config = SimpleNamespace(flag_lifetime=1)
        with patch.object(attacks.storage.flags, 'get_flag_by_str', return_value=stale_flag), \
             patch.object(attacks.game, 'get_current_game_config', return_value=config), \
             patch.object(competition, 'configured', return_value=True), \
             patch.object(competition, 'record_attack') as record:
            result = attacks.handle_attack(attacker_id=2, flag_str='MEKO{old-tick}', current_round=2)
        self.assertFalse(result.submit_ok)
        self.assertEqual(result.message, str(FlagExceptionEnum.FLAG_TOO_OLD))
        record.assert_not_called()

    def test_current_tick_flag_reaches_dynamic_recorder(self):
        current_flag = SimpleNamespace(id=22, team_id=1, task_id=11, round=2)
        config = SimpleNamespace(flag_lifetime=1)
        expected = SimpleNamespace(submit_ok=True)
        with patch.object(attacks.storage.flags, 'get_flag_by_str', return_value=current_flag), \
             patch.object(attacks.game, 'get_current_game_config', return_value=config), \
             patch.object(competition, 'configured', return_value=True), \
             patch.object(competition, 'record_attack', return_value=expected) as record:
            result = attacks.handle_attack(attacker_id=2, flag_str='MEKO{current-tick}', current_round=2)
        self.assertIs(result, expected)
        record.assert_called_once()


if __name__ == '__main__':
    unittest.main()
