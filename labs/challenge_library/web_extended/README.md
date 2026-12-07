# Web Extended: 10 authored variants

One image contains ten separately selected service variants. Set `CHALLENGE_ID`, a random per-team `CHECKER_KEY` (24+ chars), `CHALLENGE_DB`, and a persistent `/data` volume. `checker.py` follows the ForcAD `check/put/get` CLI shape. This pack is a library prototype; it is not registered in ForcAD or provisioned to pool VMs.

| ID | Level | Intended lesson | Attack path |
|---|---|---|---|
| `web.ssti.vault` | Basic | Server-side template injection | Jinja expression reads `vault` in `/render?name=...` |
| `web.ssrf.preview` | Basic–intermediate | Server-side request forgery | `/preview` can request loopback-only `/internal/brief` |
| `web.xxe.invoice` | Intermediate | XML external entity | `/invoice/parse` resolves a local-file entity from `/data/active_flag.txt` |
| `web.mass-assignment.profile` | Basic | Mass assignment / authorization | Set `role=admin` through `/profile`, then read `/admin/flag` |
| `web.race.coupon` | Intermediate | Check/use race | Concurrently redeem one coupon, then query `/coupon/flag` after duplicate credit |
| `web.debug.config` | Basic | Security misconfiguration | `/diagnostics?debug=1` reveals a secret note |
| `web.reset.predictable` | Basic | Authentication failure | Predict `/reset/recover` token from public reset information |
| `web.import.unsigned` | Basic | Data integrity failure | Submit an unsigned operator manifest |
| `web.exception.failopen` | Basic | Exception handling | Supply an invalid audit level to reach the fail-open branch |
| `web.header.trust` | Basic | Proxy trust failure | Spoof `X-Forwarded-For` on `/edge/private` |

The intended attack endpoints deliberately contain vulnerabilities. The checker flag API is independent of those paths so a defensive patch can preserve availability. Restrict `/checker/*` to the checker network at deployment; use a different key and volume per team. Run each variant in an isolated container with outbound network denied. The SSRF exercise is meant to stay on loopback inside that container.

This is authored training code, not a production web framework. The race condition is a teaching primitive, not a model for real payment logic. Use an allowlist for SSRF destinations, disable DTD/entity resolution for XML, avoid rendering user input as template source, use an explicit profile-field allowlist, and make coupon redemption transactional.

## Local deployment

```sh
docker build -t meko-web-extended .
docker run --rm -p 8080:8080 \
  -e CHALLENGE_ID=web.ssti.vault \
  -e CHECKER_KEY='replace-with-a-random-per-instance-key' \
  -v web-data:/data meko-web-extended
```

Required before competition use: review the exploit and patch path, run the checker against a live disposable container, add per-team network policy and resource limits, then register the manifest in the admin/ForcAD workflow.
