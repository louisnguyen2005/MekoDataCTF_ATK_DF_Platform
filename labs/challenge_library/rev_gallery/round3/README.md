# Reverse round 3: five independent build variants

Build with `docker build --build-arg VARIANT=N -t meko-rev-r3-N .`, where N is 1–5. Each binary uses TCP/31339 and reads a per-team `/flag.txt` on successful input.

| N | ID | Analysis target | Organizer token |
|---:|---|---|---|
| 1 | `rev.rotate.falcon` | Per-byte bit rotation | `FALCON-1` |
| 2 | `rev.hash.astra` | FNV hash and candidate recovery | `ASTRA-5` |
| 3 | `rev.permutation.orbit` | Position permutation | `ORBIT-2` |
| 4 | `rev.vm.comet` | Three-opcode VM | `COMET-3` |
| 5 | `rev.arithmetic.nebula` | Position-dependent arithmetic | `NEBULA-4` |

Provide only the compiled binary to teams. These five remain library candidates until the checker and team VM provisioning know their task IDs.
