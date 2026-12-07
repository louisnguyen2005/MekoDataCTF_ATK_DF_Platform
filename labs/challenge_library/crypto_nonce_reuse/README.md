# Crypto: Reused Stream Nonce

**ID:** `crypto.nonce-reuse` · **Difficulty:** basic/intermediate.

`GET /public` returns a known plaintext and its ciphertext, plus the latest flag encrypted with the same XOR stream and nonce. Recover the stream from the known pair and decrypt the flag. This is a deliberately broken toy construction for an isolated A/D lab, not production cryptography.

`checker.py` implements ForcAD `check`, `put`, and `get`. The checker path stores and retrieves the plaintext flag using a separate key; patching the public cryptographic flaw does not break flag checks. Provision independent random `TEAM_KEY` and `CHECKER_KEY` per team. Persist `/data` per instance. Expose `/checker/*` only to the checker network through the host firewall or proxy.

Source is a prototype. It is not registered in ForcAD, included in a pool, or validated against deployment playbooks yet.
