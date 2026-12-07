# pwn.oob.control-room

Basic out-of-bounds write. `switches[-1]` aliases the adjacent `authorized` field in the explicitly laid-out struct. Set it to `0x4d454b4f` to enter the flag path.

```sh
docker build -t meko-pwn-oob .
docker run --rm -p 31337:31337 -v "$PWD/flag.txt:/flag.txt:ro" meko-pwn-oob
```

Patch with `0 <= index && index < 4` and validate the input value. Keep the C struct layout fixed as shown so the intended primitive is reproducible.
