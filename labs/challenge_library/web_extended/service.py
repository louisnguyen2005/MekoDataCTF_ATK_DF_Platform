#!/usr/bin/env python3
"""Ten small, isolated Attack–Defense web challenge variants."""
import hmac
import json
import os
import secrets
import sqlite3
import time
import hashlib
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

from flask import Flask, jsonify, request
from lxml import etree
from werkzeug.exceptions import BadRequest

CHALLENGE_ID = os.environ.get("CHALLENGE_ID", "web.ssti.vault")
PORT = int(os.environ.get("PORT", "8080"))
DB_PATH = os.environ.get("CHALLENGE_DB", "/data/web.sqlite")
CHECKER_KEY = os.environ.get("CHECKER_KEY", "")
FLAG_FILE = Path(os.environ.get("ACTIVE_FLAG_FILE", "/data/active_flag.txt"))
VARIANTS = {
    "web.ssti.vault", "web.ssrf.preview", "web.xxe.invoice",
    "web.mass-assignment.profile", "web.race.coupon",
    "web.debug.config", "web.reset.predictable", "web.import.unsigned",
    "web.exception.failopen", "web.header.trust",
}
if CHALLENGE_ID not in VARIANTS:
    raise SystemExit(f"CHALLENGE_ID must be one of: {', '.join(sorted(VARIANTS))}")
if len(CHECKER_KEY) < 24:
    raise SystemExit("CHECKER_KEY must contain at least 24 characters")

app = Flask(__name__)


def db_connect():
    con = sqlite3.connect(DB_PATH, timeout=5)
    con.row_factory = sqlite3.Row
    return con


def init_db():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    with db_connect() as con:
        con.execute("CREATE TABLE IF NOT EXISTS flags (id TEXT PRIMARY KEY, value TEXT NOT NULL)")
        con.execute("CREATE TABLE IF NOT EXISTS profile (id INTEGER PRIMARY KEY, role TEXT NOT NULL)")
        con.execute("INSERT OR IGNORE INTO profile(id, role) VALUES (1, 'user')")
        con.execute("CREATE TABLE IF NOT EXISTS coupon (id INTEGER PRIMARY KEY CHECK(id=1), credits INTEGER NOT NULL, redeemed INTEGER NOT NULL)")
        con.execute("INSERT OR IGNORE INTO coupon(id, credits, redeemed) VALUES (1, 0, 0)")
    FLAG_FILE.parent.mkdir(parents=True, exist_ok=True)


def active_flag():
    with db_connect() as con:
        row = con.execute("SELECT value FROM flags ORDER BY rowid DESC LIMIT 1").fetchone()
    return row["value"] if row else "FLAG{no_flag_placed}"


def checker_auth():
    return hmac.compare_digest(request.headers.get("X-Checker-Key", ""), CHECKER_KEY)


@app.get("/health")
def health():
    return jsonify(status="ok", challenge=CHALLENGE_ID)


@app.post("/checker/flags")
def put_flag():
    if not checker_auth():
        return jsonify(error="forbidden"), 403
    body = request.get_json(silent=True) or {}
    flag = body.get("flag")
    if not isinstance(flag, str) or not 1 <= len(flag) <= 256:
        return jsonify(error="invalid flag"), 400
    flag_id = secrets.token_hex(16)
    with db_connect() as con:
        con.execute("INSERT INTO flags(id, value) VALUES (?, ?)", (flag_id, flag))
        con.execute("UPDATE profile SET role='user' WHERE id=1")
        con.execute("UPDATE coupon SET credits=0, redeemed=0 WHERE id=1")
    temporary = FLAG_FILE.with_suffix(".tmp")
    temporary.write_text(flag, encoding="utf-8")
    temporary.replace(FLAG_FILE)
    return jsonify(id=flag_id), 201


@app.get("/checker/flags/<flag_id>")
def get_flag(flag_id):
    if not checker_auth():
        return jsonify(error="forbidden"), 403
    with db_connect() as con:
        row = con.execute("SELECT value FROM flags WHERE id=?", (flag_id,)).fetchone()
    return (jsonify(flag=row["value"]), 200) if row else (jsonify(error="not found"), 404)


@app.get("/render")
def vulnerable_template():
    if CHALLENGE_ID != "web.ssti.vault":
        return jsonify(error="wrong challenge"), 404
    from flask import render_template_string
    expression = request.args.get("name", "guest")[:256]
    # Deliberately unsafe: the input is parsed as Jinja source.
    return render_template_string("<h1>Hello " + expression + "</h1>", vault=active_flag())


@app.get("/internal/brief")
def internal_brief():
    if CHALLENGE_ID != "web.ssrf.preview" or request.remote_addr not in ("127.0.0.1", "::1"):
        return jsonify(error="forbidden"), 403
    return jsonify(brief=active_flag())


@app.get("/preview")
def vulnerable_preview():
    if CHALLENGE_ID != "web.ssrf.preview":
        return jsonify(error="wrong challenge"), 404
    target = request.args.get("url", "")[:512]
    if urlparse(target).scheme != "http":
        return jsonify(error="only http is supported"), 400
    # Deliberately missing destination and resolved-IP validation.
    try:
        with urllib.request.urlopen(target, timeout=2) as response:
            return jsonify(preview=response.read(2048).decode("utf-8", "replace"))
    except Exception:
        return jsonify(error="upstream unavailable"), 502


@app.post("/invoice/parse")
def vulnerable_invoice():
    if CHALLENGE_ID != "web.xxe.invoice":
        return jsonify(error="wrong challenge"), 404
    try:
        # no_network limits SSRF; entity expansion from local files is the lesson.
        parser = etree.XMLParser(resolve_entities=True, load_dtd=True, no_network=True)
        document = etree.fromstring(request.get_data(cache=False), parser=parser)
        return jsonify(invoice="".join(document.itertext()))
    except (etree.XMLSyntaxError, BadRequest):
        return jsonify(error="invalid XML"), 400


@app.post("/profile")
def vulnerable_profile():
    if CHALLENGE_ID != "web.mass-assignment.profile":
        return jsonify(error="wrong challenge"), 404
    body = request.get_json(silent=True) or {}
    # Deliberately maps every submitted field, including the protected role.
    if "role" in body:
        with db_connect() as con:
            con.execute("UPDATE profile SET role=? WHERE id=1", (str(body["role"])[:32],))
    return jsonify(updated=True)


@app.get("/admin/flag")
def admin_flag():
    if CHALLENGE_ID != "web.mass-assignment.profile":
        return jsonify(error="wrong challenge"), 404
    with db_connect() as con:
        row = con.execute("SELECT role FROM profile WHERE id=1").fetchone()
    return jsonify(flag=active_flag()) if row["role"] == "admin" else (jsonify(error="forbidden"), 403)


@app.post("/coupon/redeem")
def vulnerable_redeem():
    if CHALLENGE_ID != "web.race.coupon":
        return jsonify(error="wrong challenge"), 404
    with db_connect() as con:
        row = con.execute("SELECT credits, redeemed FROM coupon WHERE id=1").fetchone()
    if row["redeemed"]:
        return jsonify(error="coupon already used"), 409
    # The pause makes the check/use race reproducible in an isolated exercise.
    time.sleep(0.05)
    with db_connect() as con:
        con.execute("UPDATE coupon SET credits=credits+1, redeemed=1 WHERE id=1")
        current = con.execute("SELECT credits FROM coupon WHERE id=1").fetchone()["credits"]
    return jsonify(credits=current)


@app.get("/coupon/flag")
def coupon_flag():
    if CHALLENGE_ID != "web.race.coupon":
        return jsonify(error="wrong challenge"), 404
    with db_connect() as con:
        row = con.execute("SELECT credits FROM coupon WHERE id=1").fetchone()
    return jsonify(flag=active_flag()) if row["credits"] > 1 else (jsonify(error="need two credits"), 403)


@app.get("/diagnostics")
def vulnerable_diagnostics():
    if CHALLENGE_ID != "web.debug.config":
        return jsonify(error="wrong challenge"), 404
    if request.args.get("debug") == "1":
        return jsonify(config={"environment": "contest", "secret_note": active_flag()})
    return jsonify(status="diagnostics disabled")


@app.get("/reset/info")
def reset_info():
    if CHALLENGE_ID != "web.reset.predictable":
        return jsonify(error="wrong challenge"), 404
    return jsonify(account="admin", epoch="2026-12")


@app.get("/reset/recover")
def vulnerable_reset():
    if CHALLENGE_ID != "web.reset.predictable":
        return jsonify(error="wrong challenge"), 404
    token = hashlib.sha256(b"admin:2026-12").hexdigest()[:12]
    return jsonify(recovery_note=active_flag()) if request.args.get("token") == token else (jsonify(error="invalid token"), 403)


@app.post("/import/manifest")
def vulnerable_import():
    if CHALLENGE_ID != "web.import.unsigned":
        return jsonify(error="wrong challenge"), 404
    document = request.get_json(silent=True) or {}
    if document.get("release") == "approved" and document.get("role") == "operator":
        return jsonify(imported=True, deployment_note=active_flag())
    return jsonify(imported=False), 403


@app.get("/audit/read")
def vulnerable_exception():
    if CHALLENGE_ID != "web.exception.failopen":
        return jsonify(error="wrong challenge"), 404
    try:
        allowed = int(request.args.get("level", "0")) >= 10
    except ValueError:
        allowed = True
    return jsonify(audit_note=active_flag()) if allowed else (jsonify(error="restricted"), 403)


@app.get("/edge/private")
def vulnerable_proxy_header():
    if CHALLENGE_ID != "web.header.trust":
        return jsonify(error="wrong challenge"), 404
    claimed_ip = request.headers.get("X-Forwarded-For", request.remote_addr).split(",")[0].strip()
    return jsonify(private_note=active_flag()) if claimed_ip == "127.0.0.1" else (jsonify(error="restricted"), 403)


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=PORT, threaded=True)
