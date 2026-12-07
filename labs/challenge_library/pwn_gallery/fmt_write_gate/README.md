# pwn.fmt.write-gate

Intermediate format-string write. The program passes the address of `authorized` as the first variadic argument to an unsafe `printf`. Use a positional `%n` conversion with a nonzero printed-character count, then the program calls `win()`.

```sh
docker build -t meko-pwn-fmt .
docker run --rm -p 31337:31337 -v "$PWD/flag.txt:/flag.txt:ro" meko-pwn-fmt
```

Patch with a constant format string (`printf("%s", input)`) and never pass application pointers as uncontrolled variadic arguments.
