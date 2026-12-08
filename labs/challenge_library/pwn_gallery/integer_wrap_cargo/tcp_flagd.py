#!/usr/bin/env python3
"""Small authenticated flag store for isolated TCP CTF services.

Run beside one challenge container on its team VM. Bind this API to a
management-only interface; never publish it to the player network.
"""
import hmac
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import secrets
import sqlite3

KEY = os.environ.get('CHECKER_KEY', '')
DB = Path(os.environ.get('FLAGD_DB', '/data/flagd.sqlite'))
FLAG = Path(os.environ.get('FLAG_FILE', '/flag.txt'))
PORT = int(os.environ.get('FLAGD_PORT', '31338'))
if len(KEY) < 24:
    raise SystemExit('CHECKER_KEY must be at least 24 characters')

def db():
    DB.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB)
    con.execute('CREATE TABLE IF NOT EXISTS flags(id TEXT PRIMARY KEY, value TEXT NOT NULL)')
    return con

class Handler(BaseHTTPRequestHandler):
    def respond(self, status, value):
        raw = json.dumps(value).encode()
        self.send_response(status); self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(raw))); self.end_headers(); self.wfile.write(raw)
    def authorized(self):
        return hmac.compare_digest(self.headers.get('X-Checker-Key', ''), KEY)
    def do_POST(self):
        if self.path != '/checker/flags' or not self.authorized(): return self.respond(403, {'error':'forbidden'})
        try:
            size = int(self.headers.get('Content-Length', '0'))
            body = json.loads(self.rfile.read(min(size, 2048)))
            flag = body.get('flag')
            if not isinstance(flag, str) or not 1 <= len(flag) <= 256: raise ValueError()
            identifier = secrets.token_hex(16)
            with db() as con: con.execute('INSERT INTO flags VALUES(?,?)', (identifier, flag))
            temp = FLAG.with_name(FLAG.name + '.tmp'); temp.write_text(flag, encoding='utf-8'); temp.replace(FLAG)
            return self.respond(201, {'id': identifier})
        except (ValueError, TypeError, json.JSONDecodeError): return self.respond(400, {'error':'invalid flag'})
    def do_GET(self):
        prefix = '/checker/flags/'
        if not self.path.startswith(prefix) or not self.authorized(): return self.respond(403, {'error':'forbidden'})
        with db() as con: row = con.execute('SELECT value FROM flags WHERE id=?', (self.path[len(prefix):],)).fetchone()
        return self.respond(200, {'flag':row[0]}) if row else self.respond(404, {'error':'missing'})
    def log_message(self, *_): pass

ThreadingHTTPServer((os.environ.get('FLAGD_BIND', '127.0.0.1'), PORT), Handler).serve_forever()
