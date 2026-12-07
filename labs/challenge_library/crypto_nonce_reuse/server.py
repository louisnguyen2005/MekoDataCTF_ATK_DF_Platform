#!/usr/bin/env python3
"""Attack-defense demo: same stream key/nonce is reused for public and flag records."""
import base64, hashlib, hmac, json, os, sqlite3, secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

KEY = os.environ.get('CHECKER_KEY', '')
TEAM_KEY = os.environ.get('TEAM_KEY', '')
DB = os.environ.get('CHALLENGE_DB', '/data/crypto.sqlite')
KNOWN = b'TEAM: mekodatactf public banner v1'
NONCE = b'fixed-nonce-v1'
if len(KEY) < 24 or len(TEAM_KEY) < 16: raise SystemExit('Configure independent checker/team keys')

def crypt(data):
    stream = hashlib.sha256(TEAM_KEY.encode() + NONCE).digest()
    return bytes(value ^ stream[i % len(stream)] for i, value in enumerate(data))

def connect():
    db=sqlite3.connect(DB,timeout=5)
    db.execute('CREATE TABLE IF NOT EXISTS flags (id TEXT PRIMARY KEY, value TEXT NOT NULL)')
    return db

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*_): pass
    def send(self,code,obj):
        data=json.dumps(obj).encode();self.send_response(code);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
    def checker(self): return hmac.compare_digest(self.headers.get('X-Checker-Key',''),KEY)
    def do_GET(self):
        if self.path=='/health': return self.send(200,{'status':'ok','service':'nonce-reuse'})
        if self.path=='/public':
            with connect() as db: rows=db.execute('SELECT id,value FROM flags ORDER BY rowid DESC LIMIT 20').fetchall()
            flags=[{'id':row[0],'ciphertext':base64.b64encode(crypt(row[1].encode())).decode()} for row in rows]
            if not flags: flags=[{'id':None,'ciphertext':base64.b64encode(crypt(b'FLAG{demo_placeholder}')).decode()}]
            return self.send(200,{'nonce':base64.b64encode(NONCE).decode(),'known_plaintext':base64.b64encode(KNOWN).decode(),'known_ciphertext':base64.b64encode(crypt(KNOWN)).decode(),'flags':flags})
        if self.path.startswith('/checker/flag/') and self.checker():
            flag_id=self.path.rsplit('/',1)[-1]
            with connect() as db: row=db.execute('SELECT value FROM flags WHERE id=?',(flag_id,)).fetchone()
            return self.send(200,{'flag':row[0]}) if row else self.send(404,{'error':'not found'})
        return self.send(403,{'error':'forbidden'})
    def do_POST(self):
        if self.path!='/checker/flag' or not self.checker(): return self.send(403,{'error':'forbidden'})
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<1024: raise ValueError()
            flag=json.loads(self.rfile.read(size))['flag']
            if not isinstance(flag,str) or not 1<=len(flag)<=256: raise ValueError()
        except (ValueError,KeyError,TypeError,json.JSONDecodeError): return self.send(400,{'error':'invalid request'})
        flag_id=secrets.token_hex(16)
        with connect() as db: db.execute('INSERT INTO flags VALUES (?,?)',(flag_id,flag))
        self.send(201,{'id':flag_id})

if __name__=='__main__':
    connect().close();ThreadingHTTPServer(('0.0.0.0',int(os.environ.get('PORT','8090'))),Handler).serve_forever()
