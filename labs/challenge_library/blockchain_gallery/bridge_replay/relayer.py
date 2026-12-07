#!/usr/bin/env python3
"""Issues source-chain-1 vouchers for the isolated replay challenge."""
import os
import secrets
from flask import Flask, jsonify, request
from eth_account import Account
from eth_account.messages import encode_defunct
from eth_utils import keccak, to_checksum_address
private_key = os.environ.get("RELAYER_PRIVATE_KEY", "")
if not private_key:
    raise SystemExit("RELAYER_PRIVATE_KEY is required")
account = Account.from_key(private_key)
app = Flask(__name__)
@app.get("/health")
def health():
    return jsonify(status="ok", relayer=account.address)
@app.get("/voucher")
def voucher():
    try:
        recipient = to_checksum_address(request.args["recipient"])
    except (KeyError, ValueError):
        return jsonify(error="invalid recipient"), 400
    nonce = secrets.randbits(64)
    payload = keccak(nonce.to_bytes(32,"big") + bytes.fromhex(recipient[2:]))
    signed = Account.sign_message(encode_defunct(primitive=payload), private_key)
    return jsonify(sourceChain=1, nonce=nonce, recipient=recipient,
                   v=signed.v, r=hex(signed.r), s=hex(signed.s))
if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("RELAYER_PORT", "8093")))
