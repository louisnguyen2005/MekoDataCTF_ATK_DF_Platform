#!/usr/bin/env python3
"""Five isolated crypto exercises with checker-managed, per-tick flags."""
import base64
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
from pathlib import Path

from Crypto.Cipher import AES
from Crypto.Util.number import getPrime, inverse, bytes_to_long, isPrime
from flask import Flask, jsonify, request

CHALLENGE_ID = os.environ.get("CHALLENGE_ID", "crypto.rsa.broadcast")
PORT = int(os.environ.get("PORT", "8091"))
DB_PATH = os.environ.get("CHALLENGE_DB", "/data/crypto-suite.sqlite")
MATERIAL_PATH = Path(os.environ.get("CRYPTO_MATERIAL", "/data/crypto-material.json"))
CHECKER_KEY = os.environ.get("CHECKER_KEY", "")
TEAM_KEY = os.environ.get("TEAM_KEY", "")
VARIANTS = {
    "crypto.rsa.broadcast", "crypto.rsa.wiener", "crypto.lcg.predict",
    "crypto.ecb.suffix-oracle", "crypto.cbc.bitflip",
    "crypto.rsa.shared-prime", "crypto.rsa.common-modulus", "crypto.rsa.close-primes",
    "crypto.dh.small-exponent", "crypto.hash.truncated-mac",
}
if CHALLENGE_ID not in VARIANTS:
    raise SystemExit(f"CHALLENGE_ID must be one of: {', '.join(sorted(VARIANTS))}")
if len(CHECKER_KEY) < 24 or len(TEAM_KEY) < 16:
    raise SystemExit("Configure independent CHECKER_KEY (24+) and TEAM_KEY (16+)")

app = Flask(__name__)
AES_KEY = hashlib.sha256(TEAM_KEY.encode()).digest()


def connect():
    con = sqlite3.connect(DB_PATH, timeout=5)
    con.row_factory = sqlite3.Row
    return con


def init_db():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    with connect() as con:
        con.execute("CREATE TABLE IF NOT EXISTS flags(id TEXT PRIMARY KEY, value TEXT NOT NULL)")


def latest_flag():
    with connect() as con:
        row = con.execute("SELECT value FROM flags ORDER BY rowid DESC LIMIT 1").fetchone()
    return row["value"] if row else "FLAG{no_flag_placed}"


def checker_auth():
    return hmac.compare_digest(request.headers.get("X-Checker-Key", ""), CHECKER_KEY)


def load_material():
    MATERIAL_PATH.parent.mkdir(parents=True, exist_ok=True)
    if MATERIAL_PATH.exists():
        material = json.loads(MATERIAL_PATH.read_text(encoding="utf-8"))
        if "shared_prime" in material:
            return material
    else:
        material = {}
    broadcast = []
    for _ in range(3):
        p, q = getPrime(256), getPrime(256)
        n = p * q
        broadcast.append({"n": str(n), "e": 3})
    p, q = getPrime(256), getPrime(256)
    phi = (p - 1) * (q - 1)
    d = 2**24 + 1
    while __import__("math").gcd(d, phi) != 1:
        d += 2
    n_wiener = p * q
    e = inverse(d, phi)
    defaults = {
        "broadcast": broadcast,
        "wiener": {"n": str(n_wiener), "e": str(e), "d": str(d)},
        "lcg_seed": secrets.randbelow(65536),
        "cbc_iv": secrets.token_bytes(16).hex(),
    }
    for name, value in defaults.items():
        material.setdefault(name, value)
    shared = getPrime(256)
    q1, q2 = getPrime(256), getPrime(256)
    close_p = getPrime(256)
    close_q = close_p + 2
    while not isPrime(close_q):
        close_q += 2
    material.update({
        "shared_prime": [str(shared*q1), str(shared*q2)],
        "close_modulus": str(close_p*close_q),
        "dh_private": secrets.randbelow(65535) + 1,
        "dh_peer": secrets.randbelow(65535) + 1,
    })
    temporary = MATERIAL_PATH.with_suffix(".tmp")
    temporary.write_text(json.dumps(material), encoding="utf-8")
    temporary.replace(MATERIAL_PATH)
    return material


MATERIAL = load_material()


def padded(data):
    size = 16 - len(data) % 16
    return data + bytes([size]) * size


def unpadded(data):
    size = data[-1]
    if not 1 <= size <= 16 or data[-size:] != bytes([size]) * size:
        raise ValueError("bad padding")
    return data[:-size]


def lcg_encrypt(flag):
    state = MATERIAL["lcg_seed"]
    output = bytearray()
    for byte in flag.encode():
        state = (25173 * state + 13849) & 0xFFFF
        output.append(byte ^ (state >> 8))
    return base64.b64encode(output).decode()


@app.get("/health")
def health():
    return jsonify(status="ok", challenge=CHALLENGE_ID)


@app.post("/checker/flags")
def put_flag():
    if not checker_auth():
        return jsonify(error="forbidden"), 403
    body = request.get_json(silent=True) or {}
    flag = body.get("flag")
    if not isinstance(flag, str) or not 1 <= len(flag) <= 48:
        return jsonify(error="flag must be 1–48 chars for the RSA exercises"), 400
    flag_id = secrets.token_hex(16)
    with connect() as con:
        con.execute("INSERT INTO flags(id, value) VALUES (?, ?)", (flag_id, flag))
    return jsonify(id=flag_id), 201


@app.get("/checker/flags/<flag_id>")
def get_flag(flag_id):
    if not checker_auth():
        return jsonify(error="forbidden"), 403
    with connect() as con:
        row = con.execute("SELECT value FROM flags WHERE id=?", (flag_id,)).fetchone()
    return (jsonify(flag=row["value"]), 200) if row else (jsonify(error="not found"), 404)


@app.get("/public")
def public_data():
    flag = latest_flag().encode()
    if CHALLENGE_ID == "crypto.rsa.broadcast":
        blocks = []
        m = bytes_to_long(flag)
        for item in MATERIAL["broadcast"]:
            n = int(item["n"])
            blocks.append({"n": str(n), "e": 3, "c": str(pow(m, 3, n))})
        return jsonify(blocks=blocks)
    if CHALLENGE_ID == "crypto.rsa.wiener":
        n, e = int(MATERIAL["wiener"]["n"]), int(MATERIAL["wiener"]["e"])
        return jsonify(n=str(n), e=str(e), c=str(pow(bytes_to_long(flag), e, n)))
    if CHALLENGE_ID == "crypto.lcg.predict":
        return jsonify(known_prefix="MekoDataCTF{", ciphertext=lcg_encrypt(flag.decode()))
    if CHALLENGE_ID == "crypto.ecb.suffix-oracle":
        return jsonify(oracle="GET /oracle?input=<URL-encoded bytes>", block_size=16)
    if CHALLENGE_ID == "crypto.cbc.bitflip":
        return jsonify(oracle="GET /cbc/issue?comment=<text>; submit token to /cbc/vault")
    if CHALLENGE_ID == "crypto.rsa.shared-prime":
        n1, n2 = map(int, MATERIAL["shared_prime"])
        m = bytes_to_long(flag)
        return jsonify(e=65537, n1=str(n1), n2=str(n2), c=str(pow(m,65537,n1)))
    if CHALLENGE_ID == "crypto.rsa.common-modulus":
        n = int(MATERIAL["wiener"]["n"])
        m = bytes_to_long(flag)
        return jsonify(n=str(n), e1=17, e2=65537, c1=str(pow(m,17,n)), c2=str(pow(m,65537,n)))
    if CHALLENGE_ID == "crypto.rsa.close-primes":
        n = int(MATERIAL["close_modulus"])
        return jsonify(n=str(n), e=65537, c=str(pow(bytes_to_long(flag),65537,n)))
    if CHALLENGE_ID == "crypto.dh.small-exponent":
        p, g = 2**127-1, 5
        a, b = MATERIAL["dh_private"], MATERIAL["dh_peer"]
        stream = hashlib.sha256(str(pow(pow(g,b,p),a,p)).encode()).digest()
        cipher = bytes(x ^ stream[i%len(stream)] for i,x in enumerate(flag))
        return jsonify(p=str(p),g=g,A=str(pow(g,a,p)),B=str(pow(g,b,p)),ciphertext=base64.b64encode(cipher).decode())
    if CHALLENGE_ID == "crypto.hash.truncated-mac":
        return jsonify(message="admin", tag_bits=8, endpoint="/auth/reveal?tag=<hex>")
    return jsonify(error="unknown challenge"), 404


@app.get("/auth/reveal")
def truncated_mac_reveal():
    if CHALLENGE_ID != "crypto.hash.truncated-mac":
        return jsonify(error="wrong challenge"), 404
    expected = hmac.new(TEAM_KEY.encode(),b"admin",hashlib.sha256).digest()[:1].hex()
    return jsonify(flag=latest_flag()) if hmac.compare_digest(request.args.get("tag",""),expected) else (jsonify(error="bad tag"),403)


@app.get("/oracle")
def ecb_oracle():
    if CHALLENGE_ID != "crypto.ecb.suffix-oracle":
        return jsonify(error="wrong challenge"), 404
    data = request.args.get("input", "").encode("utf-8")[:1024] + latest_flag().encode()
    ciphertext = AES.new(AES_KEY, AES.MODE_ECB).encrypt(padded(data))
    return jsonify(ciphertext=base64.b64encode(ciphertext).decode())


@app.get("/cbc/issue")
def cbc_issue():
    if CHALLENGE_ID != "crypto.cbc.bitflip":
        return jsonify(error="wrong challenge"), 404
    comment = request.args.get("comment", "")[:128].replace(";", "_").replace("=", "_")
    plaintext = f"comment={comment};admin=0".encode()
    iv = bytes.fromhex(MATERIAL["cbc_iv"])
    cipher = AES.new(AES_KEY, AES.MODE_CBC, iv).encrypt(padded(plaintext))
    return jsonify(token=base64.b64encode(iv + cipher).decode())


@app.post("/cbc/vault")
def cbc_vault():
    if CHALLENGE_ID != "crypto.cbc.bitflip":
        return jsonify(error="wrong challenge"), 404
    try:
        token = base64.b64decode((request.get_json(silent=True) or {}).get("token", ""), validate=True)
        if len(token) < 32 or len(token) % 16:
            raise ValueError()
        plain = unpadded(AES.new(AES_KEY, AES.MODE_CBC, token[:16]).decrypt(token[16:]))
    except (ValueError, TypeError):
        return jsonify(error="invalid token"), 400
    if b";admin=1" in plain:
        return jsonify(flag=latest_flag())
    return jsonify(error="not admin"), 403


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=PORT, threaded=True)
