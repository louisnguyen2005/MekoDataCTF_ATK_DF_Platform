# Reverse Gallery: 5 authored binaries

Round 3 adds five more binaries in [round3](round3/README.md): bit rotation, hash recovery, permutation, a tiny VM, and position-dependent arithmetic. The gallery now contains ten authored Reverse candidates.

These are small Linux/x86-64 reversing services. Each package builds a stripped binary, serves one prompt over TCP/31339, and reads the active flag from `/flag.txt`. The binary checks a token derived from static transformations, a lookup table, encoded data, VM instructions, or a rolling state machine.

| ID | Level | Analysis focus | Expected token (organizer reference) |
|---|---|---|---|
| `rev.string-reversal.vector` | Basic | String transform and control flow | `VECTOR-7` |
| `rev.lookup-table.mango` | Basic–intermediate | Per-byte substitution table | `MANGO123` |
| `rev.base64.trace` | Basic | Encoded constant and input path | `CYBER-CHECK` |
| `rev.bytecode.nova` | Intermediate | Custom instruction stream | `NOVA-5` |
| `rev.rolling-state.compass` | Intermediate | Rolling XOR/rotate state | `TRACE-ME` |

Build each directory with Docker. Mount a per-team `/flag.txt` read-only. These builds are candidate artifacts, not yet connected to the existing Rev checker or ForcAD profile. The expected tokens are included for challenge maintenance and should not be distributed with the contestant binary bundle.

Build flags use `-O2 -s -fno-ident`; that makes symbols and obvious strings less visible while preserving reproducible builds. It does not claim to defeat IDA or other disassemblers. Keep the services isolated and resource-limited.
