#!/usr/bin/env python3
"""Generic ForcAD CLI checker for the five web_extended variants."""
import json
import os
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

UP, CORRUPT, MUMBLE, DOWN, CHECK_FAILED = 101, 102, 103, 104, 110


def call(base, path, key, body=None, method=None):
    data = json.dumps(body).encode() if body is not None else None
    req = Request(base + path, data=data, method=method, headers={
        "Content-Type": "application/json", "X-Checker-Key": key,
    })
    with urlopen(req, timeout=5) as response:
        return json.loads(response.read(8192))


def main():
    try:
        action, ip = sys.argv[1:3]
        challenge_id = os.environ["CHALLENGE_ID"]
        key = os.environ["CHECKER_KEY"]
        port = int(os.environ.get("CHALLENGE_PORT", "8080"))
        if len(key) < 24:
            raise ValueError("weak checker key")
        base = f"http://{ip}:{port}"
        if action == "check" and len(sys.argv) == 3:
            if call(base, "/health", key).get("challenge") != challenge_id:
                raise ValueError("wrong service identity")
        elif action == "put" and len(sys.argv) == 6:
            placed = call(base, "/checker/flags", key, {"flag": sys.argv[4]}, "POST")
            print(json.dumps({"id": placed["id"]}), file=sys.stderr)
        elif action == "get" and len(sys.argv) == 6:
            locator = json.loads(sys.argv[3])
            found = call(base, "/checker/flags/" + locator["id"], key)
            if found.get("flag") != sys.argv[4]:
                return CORRUPT
        else:
            raise ValueError("invalid checker arguments")
        print("OK")
        return UP
    except HTTPError as exc:
        return CORRUPT if len(sys.argv) > 1 and sys.argv[1] == "get" and exc.code == 404 else MUMBLE
    except (URLError, TimeoutError, OSError):
        return DOWN
    except (KeyError, ValueError, TypeError, IndexError, json.JSONDecodeError):
        return CHECK_FAILED


if __name__ == "__main__":
    sys.exit(main())
