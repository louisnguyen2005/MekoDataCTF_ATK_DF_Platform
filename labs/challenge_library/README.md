# Challenge library

This directory is a challenge inventory and source library. Entries here do not become active services until their runtime, per-tick flag flow, checker, team VM provisioning, resource/network limits, and ForcAD task registration are completed.

The local versioned catalog can now import all 45 authored candidates as draft packages, preserve immutable package bytes and selected versions, and archive/restore a chosen version. See [ID 06–07 storage report](../../docs/KHO-CHALLENGE-ID-06-07.md). Admin UI and pool deployment are separate stages.

## New challenge count across both expansion rounds

| Service | New authored challenges | Pack | Artifact state |
|---|---:|---|---|
| Web | 10 | [web_extended](web_extended/README.md) | Flask app and generic ForcAD-shaped checker; not run against a live instance |
| Crypto | 10 | [crypto_suite](crypto_suite/README.md) | Flask app and generic ForcAD-shaped checker; not run against a live instance |
| Pwn | 10 | [pwn_gallery](pwn_gallery/README.md) | C sources and Dockerfiles; not compiled in this turn |
| Reverse | 10 | [rev_gallery](rev_gallery/README.md) | C sources and Dockerfiles; not compiled in this turn |
| Blockchain | 5 | [blockchain_gallery](blockchain_gallery/README.md) | Solidity/Foundry project sources; no RPC deployer or chain observer |
| **Total** | **45** |  |  |

IDs, difficulty, package path, and status are recorded in [`catalog.json`](catalog.json). All **45 new library candidates** still need ForcAD registration and VM provisioning.

## Existing library artifacts

| Service | Existing library entries | Current state |
|---|---:|---|
| Web | 5 | Three SQLi modes previously smoke-checked; IDOR/XSS are prototypes with known exploit/checker gaps |
| Crypto | 1 | Nonce-reuse service/checker prototype |
| Pwn | 0 | Existing live candidates are in `labs/full_rounds/challenges/pwn/` |
| Reverse | 0 | Existing live candidate is in `labs/full_rounds/challenges/rev/` |
| Blockchain | 0 | Existing source-only `FlagVault` is in `labs/full_rounds/challenges/blockchain/` |

For the configured full-round tasks, the baseline is Web 4, Crypto 3, Pwn 2, Reverse 1. Blockchain has one source challenge in the repo but does not yet have an active chain observer/checker. Do not add the library counts to the live-service totals.

## External research and reuse

The [SniperOJ Attack–Defense challenge repository](https://github.com/SniperOJ/Attack-Defense-Challenges) was used as a reference for the A/D setting and its historical Web/Pwn/Reverse collection. Its repository-level license was not confirmed during review, so no source files were copied. The new challenge code in this library is authored for this project.

FAUST's [gameserver](https://github.com/fausecteam/ctf-gameserver) and the [CTF-Doc checker guidance](https://github.com/lavish/CTF-Doc/blob/main/SERVICE.md) inform the checker separation: health checks, flag placement, and later retrieval must be independent from the intentionally vulnerable attack path. They are framework/process references, not additional challenge counts.

## Before competition use

Every prototype needs a clean build, live `check/put/get`, exploit-path confirmation, patched-service check, per-team state isolation, bounded resource use, network policy, and admin/ForcAD registry wiring. Blockchain additionally needs per-team chain deployment and flag observer/cleanup. The new entries remain unregistered until those steps are completed. Round 3 adds 22 entries: Web 5, Crypto 5, Pwn 5, Reverse 5, Blockchain 2. See [round 3 report](../../docs/BO-SUNG-CHALLENGE-VONG-3.md).
