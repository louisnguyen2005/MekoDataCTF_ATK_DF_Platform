# Pwn round 3: five independent build variants

Build with `docker build --build-arg VARIANT=N -t meko-pwn-r3-N .`, where N is 1–5. Mount a per-team flag at `/flag.txt:ro`. Each variant is a separate challenge/container, one TCP session per connection.

| N | ID | Core primitive | Level |
|---:|---|---|---|
| 1 | `pwn.signed-debit` | Negative debit changes an unsigned balance | Basic |
| 2 | `pwn.heap-note-overflow` | Heap struct overflow into privilege field | Intermediate |
| 3 | `pwn.off-by-one-packet` | Seventeenth byte changes adjacent admission byte | Basic |
| 4 | `pwn.relative-read-vault` | Negative relative read exposes a private buffer | Intermediate |
| 5 | `pwn.union-badge` | String/number union confusion changes capability | Basic |

The source contains deliberate flaws and is intended for isolated A/D exercises. The existing Pwn agent/checker does not yet know these five IDs, so they remain library candidates.
