# Crypto Suite: 10 authored variants

One image runs one of ten `CHALLENGE_ID` values at a time. Each has a distinct attack path and uses a checker-only flag storage route. Configure independent random `CHECKER_KEY` and `TEAM_KEY`, persist `/data`, and isolate each team. This pack is a standalone library prototype; it is not wired to the active Crypto service or ForcAD.

| ID | Difficulty | Technique | Player interface |
|---|---|---|---|
| `crypto.rsa.broadcast` | Basic | Håstad broadcast, textbook RSA with e=3 | Combine three ciphertexts and take an exact integer cube root |
| `crypto.rsa.wiener` | Advanced | Wiener attack on a small private exponent | Recover `d` from `(n,e)` and decrypt `c` |
| `crypto.lcg.predict` | Basic | 16-bit LCG keystream prediction | Brute the seed from the platform's `MekoDataCTF{` known prefix, reproduce stream, XOR |
| `crypto.ecb.suffix-oracle` | Intermediate | Byte-at-a-time ECB suffix recovery | Query `/oracle` with chosen input and recover the appended flag |
| `crypto.cbc.bitflip` | Intermediate | CBC malleability | Modify a prior ciphertext block to change `admin=0` into `admin=1` |
| `crypto.rsa.shared-prime` | Intermediate | Shared prime across moduli | Compute GCD of public moduli to recover the RSA key |
| `crypto.rsa.common-modulus` | Intermediate | Coprime exponents, same modulus | Apply Bézout coefficients to two ciphertexts |
| `crypto.rsa.close-primes` | Basic–intermediate | Close RSA primes | Factor by Fermat's method |
| `crypto.dh.small-exponent` | Basic | Small Diffie–Hellman secret | Brute-force the 16-bit exponent and recover the XOR stream |
| `crypto.hash.truncated-mac` | Basic | 8-bit authentication tag | Enumerate tags for a privileged message |

The suite uses standard RSA, AES, and XOR primitives in intentionally unsafe constructions. The flag size is capped at 48 characters so the three-modulus broadcast instance remains within the exact-root exercise bounds. Material is generated once into `/data/crypto-material.json`; mount that directory persistently. Do not reuse these keys or constructions outside an isolated lab.

The checker stores/retrieves the plaintext independently of the exploit path so teams can patch the vulnerable endpoints without losing tick flags. Restrict `/checker/*` to the checker network. Before event use, run the ForcAD CLI contract against each variant, review patch behavior, and provision resource limits.
