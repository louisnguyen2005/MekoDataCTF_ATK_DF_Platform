# pwn.uaf.archivist

Intermediate use-after-free read. The delete branch frees the note but leaves `current` pointing to the released allocation. The show branch dereferences that stale pointer. A short text flag is stored after the allocator metadata area to make this deterministic on the provided glibc family.

```sh
docker build -t meko-pwn-uaf .
docker run --rm -p 31337:31337 -v "$PWD/flag.txt:/flag.txt:ro" meko-pwn-uaf
```

Send `d` and then `s` on the same connection. Patch by clearing the pointer after `free` and rejecting reads of deleted notes.
