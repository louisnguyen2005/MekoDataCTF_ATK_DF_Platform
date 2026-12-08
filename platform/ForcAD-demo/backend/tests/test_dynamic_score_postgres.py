"""Opt-in PostgreSQL test of dynamic checker score, SLA, status and audit wiring."""
from contextlib import contextmanager
from decimal import Decimal
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import psycopg2
from psycopg2 import extras

from lib.storage import battle_log, competition, dynamic_challenges, scoring, utils


@unittest.skipUnless(os.environ.get('MEKO_TEST_POSTGRES_HOST'), 'isolated PostgreSQL not configured')
class DynamicScorePostgresTests(unittest.TestCase):
    def setUp(self):
        self.host = os.environ['MEKO_TEST_POSTGRES_HOST']
        self.schema = f'meko_dynamic_test_{os.getpid()}'
        admin = self.connect(search_path=False)
        with admin:
            with admin.cursor() as cursor:
                cursor.execute(f'CREATE SCHEMA {self.schema}')
        admin.close()
        with self.db_cursor() as (conn, cursor):
            cursor.execute('CREATE TABLE Teams(id INTEGER PRIMARY KEY,name TEXT,active BOOLEAN)')
            cursor.execute('CREATE TABLE Tasks(id INTEGER PRIMARY KEY,checker TEXT,active BOOLEAN)')
            cursor.execute('CREATE TABLE Flags(id INTEGER PRIMARY KEY,team_id INTEGER,task_id INTEGER,round INTEGER)')
            cursor.execute('CREATE TABLE StolenFlags(flag_id INTEGER,attacker_id INTEGER,submit_time TIMESTAMPTZ,PRIMARY KEY(flag_id,attacker_id))')
            cursor.execute('CREATE TABLE MekodataSLA(team_id INTEGER,tick INTEGER,status INTEGER,points NUMERIC)')
            cursor.execute('CREATE TABLE TeamTasks(team_id INTEGER,task_id INTEGER,status INTEGER,checks INTEGER,checks_passed INTEGER,stolen INTEGER DEFAULT 0,lost INTEGER DEFAULT 0)')
            cursor.execute('CREATE TABLE MekodataTickHealth(team_id INTEGER,tick INTEGER,probes INTEGER,downs INTEGER,last_status INTEGER,PRIMARY KEY(team_id,tick))')
            cursor.execute('CREATE TABLE MekodataBattleEvents(id BIGSERIAL PRIMARY KEY,event_type TEXT,data JSONB)')
            cursor.execute('CREATE TABLE MekodataRoundControl(id INTEGER PRIMARY KEY,enabled BOOLEAN,resetting BOOLEAN)')
            cursor.execute('CREATE TABLE MekodataSubmissionBans(team_id INTEGER,banned BOOLEAN)')
            cursor.execute('INSERT INTO MekodataRoundControl VALUES(1,true,false)')
            cursor.execute("INSERT INTO Teams VALUES(1,'Victim',true),(2,'Attacker',true)")
            cursor.execute("INSERT INTO Tasks VALUES(11,'/checkers/dynamic/launchers/web.sample.py',true)")
            cursor.execute('INSERT INTO TeamTasks VALUES(1,11,101,0,0),(2,11,101,0,0)')
            cursor.execute('INSERT INTO Flags VALUES(21,1,11,1),(22,1,11,2)')
            conn.commit()

    def connect(self, search_path=True):
        conn = psycopg2.connect(host=self.host, port=5432,
                                user='mekotest', password='testonly', dbname='mekotest')
        if search_path:
            with conn.cursor() as cursor:
                cursor.execute(f'SET search_path TO {self.schema}')
            conn.commit()
        return conn

    @contextmanager
    def db_cursor(self, dict_cursor=False):
        conn = self.connect()
        cursor = conn.cursor(cursor_factory=extras.RealDictCursor if dict_cursor else None)
        try:
            yield conn, cursor
        finally:
            cursor.close()
            conn.close()

    def tearDown(self):
        admin = self.connect(search_path=False)
        with admin:
            with admin.cursor() as cursor:
                cursor.execute(f'DROP SCHEMA {self.schema} CASCADE')
        admin.close()

    def test_score_health_and_audit_for_dynamic_task(self):
        teams = [SimpleNamespace(id=1), SimpleNamespace(id=2)]
        tasks = [SimpleNamespace(id=11)]
        def probe(args):
            team, task, tick = args
            return team.id, task.id, 104 if team.id == 1 and tick == 1 else 101
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'registry.json').write_text(json.dumps({'schema_version': 1, 'challenges': {
                'web.sample': {'lab': 'full_rounds', 'active_version': '1.0.0', 'versions': {
                    '1.0.0': {'digest': 'a' * 64, 'checker_sha256': 'b' * 64,
                              'checker': 'releases/web.sample/1.0.0/' + 'a' * 64 + '/checker.py',
                              'secret': 'private/web.sample/1.0.0.json'}}}}}), encoding='utf8')
            lifecycle = {'lab': 'full_rounds', 'phase': 'running', 'tick': 1, 'slot': None}
            with patch.object(dynamic_challenges, 'ROOT', root), patch.object(utils, 'db_cursor', self.db_cursor), \
                 patch.object(competition, 'health_probe', probe), patch.object(competition, 'accepting', return_value=True), \
                 patch.object(competition, 'state', return_value=lifecycle), \
                 patch.object(competition.storage.game, 'update_game_state'):
                result = SimpleNamespace(attacker_id=2, attacker_delta=0, submit_ok=False,
                                         victim_id=0, task_id=0, victim_delta=0, message='')
                flag = SimpleNamespace(id=21, team_id=1, task_id=11, round=1)
                accepted = competition.record_attack(result, flag)
                self.assertTrue(accepted.submit_ok)
                self.assertEqual(accepted.attacker_delta, 30.0)
                results = competition.run_health_probes(teams, tasks, 1)
                self.assertEqual(results, [(1, 11, 104), (2, 11, 101)])
                with self.db_cursor() as (conn, cursor):
                    cursor.execute('SELECT team_id,status FROM TeamTasks ORDER BY team_id')
                    self.assertEqual(cursor.fetchall(), [(1, 104), (2, 101)])
                    # The ticker resets the displayed status at the start of each tick.
                    cursor.execute('UPDATE TeamTasks SET status=101')
                    conn.commit()
                lifecycle['tick'] = 2
                second = SimpleNamespace(attacker_id=2, attacker_delta=0, submit_ok=False,
                                         victim_id=0, task_id=0, victim_delta=0, message='')
                next_tick_flag = SimpleNamespace(id=22, team_id=1, task_id=11, round=2)
                accepted = competition.record_attack(second, next_tick_flag)
                self.assertTrue(accepted.submit_ok)
                self.assertEqual(accepted.attacker_delta, 30.0)
                results = competition.run_health_probes(teams, tasks, 2)
                self.assertEqual(results, [(1, 11, 101), (2, 11, 101)])
                battle_log.append('checker_check', {'challenge_id': 'web.sample', 'task_id': 11,
                                                    'team_id': 1, 'status': 104})
        root.mkdir()
        (root / 'registry.json').write_text(json.dumps({'schema_version': 1, 'challenges': {
            'web.sample': {'lab': 'full_rounds', 'active_version': '1.0.0', 'versions': {
                '1.0.0': {'digest': 'a' * 64, 'checker_sha256': 'b' * 64,
                          'checker': 'releases/web.sample/1.0.0/' + 'a' * 64 + '/checker.py',
                          'secret': 'private/web.sample/1.0.0.json'}}}}}), encoding='utf8')
        with self.db_cursor(dict_cursor=True) as (conn, cursor):
            cursor.execute('SELECT team_id,status,checks,checks_passed,stolen,lost FROM TeamTasks ORDER BY team_id')
            statuses = cursor.fetchall()
            self.assertEqual([row['status'] for row in statuses], [101, 101])
            self.assertEqual([row['checks'] for row in statuses], [2, 2])
            self.assertEqual([row['checks_passed'] for row in statuses], [1, 2])
            self.assertEqual([row['stolen'] for row in statuses], [0, 2])
            self.assertEqual([row['lost'] for row in statuses], [2, 0])
            cursor.execute('SELECT team_id,tick,downs FROM MekodataTickHealth ORDER BY tick,team_id')
            downs = cursor.fetchall()
            self.assertEqual([(row['team_id'], row['tick'], row['downs']) for row in downs],
                             [(1, 1, 1), (2, 1, 0), (1, 2, 0), (2, 2, 0)])
            cursor.execute('SELECT attacker_id,flag_id FROM StolenFlags')
            self.assertEqual(cursor.fetchall(), [{'attacker_id': 2, 'flag_id': 21}, {'attacker_id': 2, 'flag_id': 22}])
            for row in downs:
                points = scoring.tick_sla_points(row['downs'])
                cursor.execute('INSERT INTO MekodataSLA VALUES(%s,%s,%s,%s)',
                               (row['team_id'], row['tick'], 104 if row['downs'] else 101, points))
            conn.commit()
            cursor.execute('SELECT event_type,data FROM MekodataBattleEvents')
            event = cursor.fetchone()
            self.assertEqual(event['data']['challenge_id'], 'web.sample')
            self.assertEqual(event['data']['status'], 104)
            lifecycle = {'lab': 'full_rounds', 'phase': 'running', 'tick': 2, 'slot': None}
            with patch.object(competition.storage.game, 'get_real_round', return_value=1):
                with patch.object(dynamic_challenges, 'ROOT', root):
                    paths = dynamic_challenges.all_paths_for_settings({'prefix': '/checkers/full_rounds/'})
                    self.assertEqual(paths, ['/checkers/dynamic/launchers/web.sample.py'])
                    cursor.execute('SELECT k.checker LIKE ANY(%s) AS matches FROM Tasks k WHERE id=11',
                                   (['/checkers/full_rounds/%', *paths],))
                    self.assertTrue(cursor.fetchone()['matches'])
                    ranked = competition.scores(lifecycle, cursor=cursor)
            self.assertEqual([row['name'] for row in ranked], ['Attacker', 'Victim'])
            self.assertEqual(ranked[0]['flag_points'], 2460)
            self.assertEqual(ranked[1]['flag_points'], 2340)
            self.assertEqual(round(ranked[0]['sla'], 2), 0.20)
            self.assertEqual(round(ranked[1]['sla'], 2), 0.19)
            self.assertEqual(round(ranked[0]['total'], 1), 492.0)
            self.assertEqual(round(ranked[1]['total'], 1), 444.6)


if __name__ == '__main__':
    unittest.main()
