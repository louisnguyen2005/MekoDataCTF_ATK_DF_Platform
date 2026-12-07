#!/usr/bin/env python3
"""Isolated A/D web challenge. Deploy one process and database per team and variant."""
import hmac
import json
import os
import re
import secrets
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

MODE = os.environ.get('CHALLENGE_MODE', 'catalog')
if MODE not in ('catalog', 'archive', 'ledger', 'xss', 'idor'):
    raise SystemExit('Invalid CHALLENGE_MODE')
KEY = os.environ.get('CHECKER_KEY', '')
if len(KEY) < 24:
    raise SystemExit('CHECKER_KEY must contain at least 24 characters')
DB = os.environ.get('CHALLENGE_DB', '/data/challenge.sqlite')
PREFIX = '/challenges/' + MODE

def connect():
    connection = sqlite3.connect(DB, timeout=5)
    connection.execute('CREATE TABLE IF NOT EXISTS records (id TEXT PRIMARY KEY, owner TEXT NOT NULL, title TEXT NOT NULL, flag TEXT NOT NULL)')
    return connection

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def reply(self, code, body):
        encoded = json.dumps(body).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def authenticated(self):
        return hmac.compare_digest(self.headers.get('X-Checker-Key', ''), KEY)

    def do_POST(self):
        if urlparse(self.path).path != PREFIX + '/records' or not self.authenticated():
            return self.reply(403, {'error': 'forbidden'})
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 4096:
                raise ValueError()
            body = json.loads(self.rfile.read(size))
            flag = body['flag']
            if not isinstance(flag, str) or not 1 <= len(flag) <= 256:
                raise ValueError()
        except (ValueError, KeyError, TypeError, json.JSONDecodeError):
            return self.reply(400, {'error': 'invalid request'})
        record_id, owner = secrets.token_hex(16), secrets.token_hex(16)
        with connect() as db:
            db.execute('INSERT INTO records VALUES (?,?,?,?)', (record_id, owner, 'record-' + record_id[:8], flag))
        self.reply(201, {'id': record_id, 'owner': owner})

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == PREFIX + '/health':
            return self.reply(200, {'status': 'ok', 'mode': MODE})
        if MODE == 'xss' and parsed.path == PREFIX + '/render':
            query = parse_qs(parsed.query).get('q', [''])[0][:200]
            body = ('<!doctype html><meta charset="utf-8"><title>Announcement</title>'
                    '<main><h1>Announcements</h1><div class="query">' + query + '</div></main>').encode()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if MODE == 'idor':
            public_match = re.fullmatch(re.escape(PREFIX) + r'/profiles/([0-9a-f]{32})', parsed.path)
            if public_match:
                with connect() as db:
                    row = db.execute('SELECT title, flag FROM records WHERE id=?', (public_match.group(1),)).fetchone()
                return self.reply(200, {'title': row[0], 'private_note': row[1]}) if row else self.reply(404, {'error': 'not found'})
        match = re.fullmatch(re.escape(PREFIX) + r'/records/([0-9a-f]{32})', parsed.path)
        if match:
            if not self.authenticated():
                return self.reply(403, {'error': 'forbidden'})
            with connect() as db:
                row = db.execute('SELECT flag FROM records WHERE id=?', (match.group(1),)).fetchone()
            return self.reply(200, {'flag': row[0]}) if row else self.reply(404, {'error': 'not found'})
        if parsed.path != PREFIX + '/search' or MODE in ('xss', 'idor'):
            return self.reply(404, {'error': 'not found'})
        params = parse_qs(parsed.query)
        query = params.get('q', [''])[0][:200]
        # Intentionally vulnerable attack surface for a team to patch. Different
        # query contexts give each variant a distinct exploit surface.
        if MODE == 'catalog':
            sql = "SELECT title, flag FROM records WHERE title = '" + query + "'"
        elif MODE == 'archive':
            sql = "SELECT title, flag FROM records WHERE title LIKE '%" + query + "%' AND owner = 'public'"
        else:
            sql = 'SELECT title, flag FROM records WHERE title = "' + query + '" AND owner = "public"'
        try:
            with connect() as db:
                rows = db.execute(sql).fetchmany(30)
            self.reply(200, {'results': [{'title': r[0], 'value': r[1]} for r in rows]})
        except sqlite3.Error:
            self.reply(400, {'error': 'invalid search'})

if __name__ == '__main__':
    connect().close()
    ThreadingHTTPServer(('0.0.0.0', int(os.environ.get('PORT', '8080'))), Handler).serve_forever()
