#!/usr/bin/env python3
"""ForcAD check/put/get CLI for crypto_suite variants."""
import json
import os
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

UP, CORRUPT, MUMBLE, DOWN, CHECK_FAILED = 101, 102, 103, 104, 110


def call(base, path, key, body=None, method=None):
    raw = json.dumps(body).encode() if body is not None else None
    req = Request(base + path, data=raw, method=method, headers={"Content-Type": "application/json", "X-Checker-Key": key})
    with urlopen(req, timeout=5) as response:
        return json.loads(response.read(16384))


def main():
    try:
        action, ip = sys.argv[1:3]
        challenge_id, key = os.environ["CHALLENGE_ID"], os.environ["CHECKER_KEY"]
        base = f"http://{ip}:{int(os.environ.get('CHALLENGE_PORT', '8091'))}"
        if len(key) < 24:
            raise ValueError("weak checker key")
        if action == "check" and len(sys.argv) == 3:
            if call(base, "/health", key).get("challenge") != challenge_id:
                raise ValueError("wrong service identity")
            if call(base, "/public", key) is None:
                raise ValueError("public challenge data missing")
        elif action == "put" and len(sys.argv) == 6:
            result = call(base, "/checker/flags", key, {"flag": sys.argv[4]}, "POST")
            print(json.dumps({"id": result["id"]}), file=sys.stderr)
        elif action == "get" and len(sys.argv) == 6:
            locator = json.loads(sys.argv[3])
            result = call(base, "/checker/flags/" + locator["id"], key)
            if result.get("flag") != sys.argv[4]:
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
