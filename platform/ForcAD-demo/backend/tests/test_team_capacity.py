from contextlib import contextmanager
import unittest
from unittest.mock import Mock, patch

from lib.storage import teams


class TeamRosterLimits(unittest.TestCase):
    def test_create_rejects_eleventh_active_team_and_rolls_back(self):
        cursor = Mock()
        cursor.fetchone.return_value = (10,)
        conn = Mock()

        @contextmanager
        def db_cursor():
            yield conn, cursor

        team = Mock()
        with patch.object(teams.storage.utils, 'db_cursor', db_cursor):
            with self.assertRaises(teams.ActiveTeamLimitReached):
                teams.create_team(team)

        self.assertTrue(conn.rollback.called)
        self.assertFalse(team.insert.called)
        self.assertIn('LOCK TABLE Teams IN EXCLUSIVE MODE', cursor.execute.call_args_list[0].args[0])

    def test_reactivation_also_obeys_active_team_limit(self):
        cursor = Mock()
        cursor.fetchone.side_effect = [('old-token', False), (10,)]
        conn = Mock()

        @contextmanager
        def db_cursor():
            yield conn, cursor

        team = Mock(id=4, active=True)
        with patch.object(teams.storage.utils, 'db_cursor', db_cursor):
            with self.assertRaises(teams.ActiveTeamLimitReached):
                teams.update_team(team)

        self.assertTrue(conn.rollback.called)
        self.assertFalse(team.get_update_query.called)

    def test_deactivating_team_revokes_its_flag_token(self):
        cursor = Mock()
        cursor.fetchone.return_value = ('revoked-token',)
        conn = Mock()
        pipe = Mock()

        @contextmanager
        def db_cursor():
            yield conn, cursor

        @contextmanager
        def redis_pipeline(transaction=True):
            yield pipe

        with patch.object(teams.storage.utils, 'db_cursor', db_cursor), \
                patch.object(teams.storage.utils, 'redis_pipeline', redis_pipeline), \
                patch.object(teams.storage.caching, 'flush_teams_cache'):
            teams.delete_team(9)

        pipe.delete.assert_called_once_with(teams.CacheKeys.team_by_token('revoked-token'))
        pipe.execute.assert_called_once_with()


if __name__ == '__main__':
    unittest.main()
