# Rev: String Cheese

This replaces the supplied `string_cheese` executable with a new four-stage reversing challenge. The original input binary remains as `string-cheese-original` for provenance.

## Player artifact

`challenge` is a stripped x86-64 PIE executable. It has stack protection, full RELRO, and a non-executable stack. The accepted strings are not stored as plaintext. Each successful stage derives state consumed by the following stage:

1. Recover the calibration phrase from a permuted byte table and per-position mask.
2. Reproduce a 32-bit rolling state from that phrase, including unsigned wraparound.
3. Reproduce a 64-bit mixing function using the prior state.
4. Recover an archive checksum whose mask combines the stage 2 and stage 3 values.
5. The program reads the active flag from `flag.txt` only after all four checks pass.

The layers require control-flow tracing and arithmetic/data-flow reconstruction in IDA or another disassembler. There is no debugger detection or timing trick; the challenge remains deterministic and works in a normal x86-64 Linux environment.

## Build and local run

```sh
make clean challenge
printf '%s\n' 'MekoDataCTF{local_sample}' > flag.txt
./challenge
```

`reference.py` is the checker-side solver. It runs the executable in a temporary directory with the active flag and supplies the four expected responses. The challenge binary itself contains no flag value; a ForcAD adapter must provide the current tick flag as `flag.txt` in the isolated challenge working directory.

The Docker service in `../compose.yml` mounts a per-team flag directory read-only at `/challenge-data`; put the current tick value in `/challenge-data/flag.txt`. The same binary is used locally and over TCP port 31339.

## Runtime properties

- Build reproducibly with `make` and GCC on x86-64 Linux.
- `challenge` is intentionally stripped; `string_cheese.c` is retained for maintainers.
- Flag storage is external to the binary and can be replaced on each PUT/tick.
- The challenge is layered reversing practice, not a claim of AI-proof obfuscation.
