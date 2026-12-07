# Attack–Defense challenge bundle

| Category | Challenge | Built artifacts | Operational state |
| --- | --- | --- | --- |
| Crypto | Curveball | ECC client-generator challenge with ticket redemption separated from flag read | Connected to Crypto service port 9011 and ForcAD checker |
| Crypto | Padding Oracle | CBC padding oracle followed by record-bound archive decryption | Connected to Crypto service port 9012 and ForcAD checker |
| Crypto | RSA Broadcast | Three-recipient, exponent-3 broadcast challenge | Connected to Crypto service port 9013 and ForcAD checker |
| Pwn | Veighty Machinery | Supplied non-PIE bytecode cannon | Per-team Docker TCP service on port 31337; checker performs PUT/GET and live TCP check |
| Pwn | Treasury | Supplied PIE treasury binary | Per-team Docker TCP service on port 31338; checker performs PUT/GET and live TCP check |
| Rev | String Cheese | Rebuilt four-stage stripped PIE; flag read from external `flag.txt` | Per-team Docker TCP service on port 31339; checker replays all four layers and checks the active flag |
| Blockchain | FlagVault | Solidity reentrancy contract with a runnable exploit test and deployment script | Foundry build/test pass and the deploy script compiles; per-team chain isolation, tick flag observer, and ForcAD checker remain |

Web, Crypto, Pwn, and Rev tasks are wired into the two ForcAD profiles. Blockchain remains a source-only challenge pending chain deployment and its observer checker.

See each challenge directory for its build inputs, current flag handling, and runtime requirements.

## Checker and flag agent (new)

- `flag_agent.py` — token-authenticated TCP/JSON agent for the team VM. It rewrites each per-tick flag in place so read-only challenge mounts follow the tick, and clears those files when a competition is reset.
- `checker.py` — `check`/`put`/`get` for `veighty_machinery`, `treasury`, `string_cheese`. Rev replays all four layers against the live service and requires the active flag in its output.
- `provisioning/install-meko-challenges.yml` installs Docker Compose services and the flag agent on each team VM. `prepare-meko-checker.yml` loads each agent token into the root-only checker config. Competition restart prunes Pwn/Rev tick flags.
- `python3 test_checker.py` runs offline checks (real agent, real Rev binary, stub Pwn banners): put/get per tick, stale-flag detection, cleanup, DOWN, bad token.

Still open: Blockchain RPC provisioning and the ForcAD observer checker.
