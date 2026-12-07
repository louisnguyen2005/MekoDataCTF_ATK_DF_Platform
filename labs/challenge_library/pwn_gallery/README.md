# Pwn Gallery: 5 authored binary challenges

Round 3 adds five more binary modes in [round3](round3/README.md): signed debit, heap note overflow, off-by-one packet, relative read vault, and union badge. The gallery now contains ten authored Pwn candidates.

These five packages are standalone Linux/x86-64 training binaries. Each Dockerfile builds one service, listens on TCP/31337 through `socat`, and reads its flag from a mounted file. They are source/build candidates only: the Pwn ForcAD checker and team-VM provisioning have not been extended to these IDs.

| ID | Level | Vulnerability | Intended goal |
|---|---|---|---|
| `pwn.ret2win.buoy` | Basic | Stack buffer overflow | Return to `win()` |
| `pwn.fmt.write-gate` | Intermediate | Format string with a supplied pointer | Use `%n` to change the authorization word |
| `pwn.uaf.archivist` | Intermediate | Use-after-free read | Read a freed note retained through a stale pointer |
| `pwn.integer-wrap.cargo` | Basic–intermediate | Truncation of a 16-bit length to 8 bits | Pass a small-size check, then overflow the neighboring access field |
| `pwn.oob.control-room` | Basic | Negative index out-of-bounds write | Set the authorization field before the array |

Build one image from its own directory. Mount a per-team flag file at `/flag.txt`. The binaries intentionally disable stack canaries and PIE for reproducibility; keep the container isolated, non-root, resource-limited, and without host mounts other than the read-only flag file. Do not deploy these binaries on a public or shared host.

The vulnerabilities are deliberately different from each other. The UAF is a deterministic stale read rather than allocator-dependent code execution, making it suitable as a first heap lesson. The README in each package gives the local build and intended attack surface.
