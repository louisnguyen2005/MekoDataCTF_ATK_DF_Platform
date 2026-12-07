# pwn.ret2win.buoy

Basic stack overflow. The 32-byte local buffer receives up to 128 bytes. Redirect control flow to the non-PIE `win()` function to print the mounted `/flag.txt`.

```sh
docker build -t meko-pwn-ret2win .
docker run --rm -p 31337:31337 -v "$PWD/flag.txt:/flag.txt:ro" meko-pwn-ret2win
```

Build expects Linux x86-64. Disable the overflow by using a bounded read and preserve a stable checker path in an A/D patch.
