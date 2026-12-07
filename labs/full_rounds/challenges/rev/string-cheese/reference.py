"""Checker-side reference for the four-layer Rev challenge."""
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def answers():
    encoded = [0x27, 0x71, 0x01, 0x84, 0xc4, 0xb9, 0x1f, 0xb6]
    order = [4, 1, 7, 0, 6, 3, 2, 5]
    mask = [0xa7, 0x19, 0xd3, 0x42, 0x6c, 0xe1, 0x35, 0x8b]
    phrase = bytes(encoded[order[i]] ^ mask[i] for i in range(8))

    value = 0x6d2b79f5
    for i, char in enumerate(phrase):
        value ^= (char + i * 0x45d9f3b) & 0xffffffff
        value = ((value << 7) | (value >> 25)) & 0xffffffff
        value = value * 0x27d4eb2d & 0xffffffff
    state = (value ^ (value >> 16) ^ 0x91c4a72b) & 0xffffffff

    seal = ((state << 32) | (state ^ 0xa3b1c2d3)) & 0xffffffffffffffff
    seal ^= seal >> 30
    seal = seal * 0xbf58476d1ce4e5b9 & 0xffffffffffffffff
    seal ^= seal >> 27
    seal = seal * 0x94d049bb133111eb & 0xffffffffffffffff
    seal ^= seal >> 31
    seal ^= 0x6a09e667f3bcc909

    q = [0x89, 0x35, 0x15, 0x32, 0x95, 0x04, 0x36, 0x39, 0x87, 0x58]
    r = [0x55, 0x7e, 0x07, 0x14, 0x3f, 0x65, 0x2d, 0x45, 0x0e, 0x53]
    checksum = bytes(
        q[i] ^ r[i] ^ ((state >> ((i % 4) * 8)) & 0xff)
        ^ ((seal >> ((i % 8) * 8)) & 0xff)
        for i in range(len(q))
    )
    return phrase.decode(), f"{state:08x}", f"{seal:016x}", checksum.decode()


def check(flag, binary=ROOT / "challenge"):
    with tempfile.TemporaryDirectory(prefix="meko-rev-") as folder:
        work = Path(folder)
        executable = work / "challenge"
        shutil.copy2(binary, executable)
        executable.chmod(0o700)
        (work / "flag.txt").write_text(flag + "\n", encoding="ascii")
        return subprocess.run(
            [str(executable)], input="\n".join(answers()) + "\n",
            text=True, capture_output=True, cwd=work, timeout=2,
        )


if __name__ == "__main__":
    import sys
    result = check(sys.argv[1])
    print(result.stdout, end="")
    raise SystemExit(result.returncode)
