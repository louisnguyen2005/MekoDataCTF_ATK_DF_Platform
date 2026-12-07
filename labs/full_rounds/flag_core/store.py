"""Persistent per-challenge flag placements for Attack–Defense services.

The checker owns the lifecycle. Public challenge endpoints must expose their
own intended attack surface; they must not expose this store or its token.
"""
import hmac
import re
import sqlite3

_RECORD = re.compile(r'[a-f0-9]{24,64}\Z')
_FLAG = re.compile(r'MekoDataCTF\{[A-Za-z0-9]{16,64}\}\Z')


class FlagStore:
    def __init__(self, path, token):
        if not isinstance(token, str) or not token:
            raise ValueError('missing checker token')
        self.path, self.token = str(path), token
        with self._connect() as db:
            db.executescript('''CREATE TABLE IF NOT EXISTS placements (
                challenge TEXT NOT NULL, record TEXT NOT NULL, flag TEXT NOT NULL,
                tick INTEGER NOT NULL, PRIMARY KEY(challenge, record));
                CREATE INDEX IF NOT EXISTS placements_tick ON placements(challenge, tick);
                CREATE TABLE IF NOT EXISTS windows (challenge TEXT PRIMARY KEY, oldest INTEGER NOT NULL);''')

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.execute('PRAGMA busy_timeout=15000')
        return db

    def _authorize(self, token, challenge):
        if not isinstance(token, str) or not hmac.compare_digest(token, self.token):
            raise PermissionError('unauthorized')
        if not isinstance(challenge, str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,47}', challenge):
            raise ValueError('invalid challenge')

    def put(self, token, challenge, record, flag, tick):
        self._authorize(token, challenge)
        if not isinstance(record, str) or not _RECORD.fullmatch(record):
            raise ValueError('invalid record')
        if not isinstance(flag, str) or not _FLAG.fullmatch(flag):
            raise ValueError('invalid flag')
        if type(tick) is not int or not 0 <= tick <= 1000000:
            raise ValueError('invalid tick')
        with self._connect() as db:
            db.execute('BEGIN IMMEDIATE')
            window = db.execute('SELECT oldest FROM windows WHERE challenge=?', (challenge,)).fetchone()
            if window and tick < window[0]:
                raise ValueError('expired tick')
            old = db.execute('SELECT flag,tick FROM placements WHERE challenge=? AND record=?', (challenge, record)).fetchone()
            if old and old != (flag, tick):
                raise ValueError('record conflict')
            db.execute('INSERT OR IGNORE INTO placements VALUES(?,?,?,?)', (challenge, record, flag, tick))
        return record

    def get(self, token, challenge, record):
        self._authorize(token, challenge)
        with self._connect() as db:
            row = db.execute('SELECT flag FROM placements WHERE challenge=? AND record=?', (challenge, record)).fetchone()
        return row[0] if row else None

    def prune(self, token, challenge, oldest_tick):
        self._authorize(token, challenge)
        if type(oldest_tick) is not int or not 0 <= oldest_tick <= 1000000:
            raise ValueError('invalid tick')
        with self._connect() as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('INSERT INTO windows VALUES(?,?) ON CONFLICT(challenge) DO UPDATE SET oldest=max(oldest,excluded.oldest)', (challenge, oldest_tick))
            oldest = db.execute('SELECT oldest FROM windows WHERE challenge=?', (challenge,)).fetchone()[0]
            return db.execute('DELETE FROM placements WHERE challenge=? AND tick<?', (challenge, oldest)).rowcount
