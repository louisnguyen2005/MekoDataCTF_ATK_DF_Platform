# pwn.integer-wrap.cargo

Basic–intermediate truncation/overflow. The input length is 16-bit, checked only after narrowing to 8 bits, then the original 16-bit value is passed to `read`. A value of 288 passes the 32-byte check but overwrites the neighboring `clearance` field.

```sh
docker build -t meko-pwn-wrap .
docker run --rm -p 31337:31337 -v "$PWD/flag.txt:/flag.txt:ro" meko-pwn-wrap
```

Send the decimal length followed by a 288-byte manifest. Encode `0x4d454b4f` in the target's native little-endian byte order at offset 32. Patch by validating and using the same full-width length, and by reading into a length-checked bounded buffer.
