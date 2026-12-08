#!/usr/bin/env python3
"""ForcAD CLI checker for web_extended variants."""
import json
import os
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

UP, CORRUPT, MUMBLE, DOWN, CHECK_FAILED = 101, 102, 103, 104, 110

# Exercise a legitimate public operation, in addition to the health endpoint.
# These requests do not rely on exploiting the challenge and must keep working
# after teams patch the vulnerability.
PUBLIC_CHECKS = {
    'web.ssti.vault': ('/render?name=guest', 'html'),
    'web.ssrf.preview': ('/preview?url=invalid', 'json'),
    'web.xxe.invoice': ('/invoice/parse', 'xml'),
    'web.mass-assignment.profile': ('/profile', 'profile'),
    'web.race.coupon': ('/coupon/flag', 'protected'),
    'web.debug.config': ('/diagnostics', 'json'),
    'web.reset.predictable': ('/reset/info', 'json'),
    'web.import.unsigned': ('/import/manifest', 'protected_post'),
    'web.exception.failopen': ('/audit/read', 'protected'),
    'web.header.trust': ('/edge/private', 'protected'),
}


def public_check(base, challenge_id):
    path, kind = PUBLIC_CHECKS[challenge_id]
    body = {'profile': b'{"name":"guest"}', 'xml': b'<invoice>ok</invoice>',
            'protected_post': b'{}'}.get(kind)
    headers = {'Content-Type': 'application/xml' if kind == 'xml' else 'application/json'}
    request = Request(base + path, data=body, headers=headers)
    try:
        with urlopen(request, timeout=5) as response:
            status, data = response.status, response.read(8192)
    except HTTPError as exc:
        status, data = exc.code, exc.read(8192)
    if challenge_id == 'web.ssrf.preview':
        expected = (400,)
    elif challenge_id == 'web.header.trust':
        # The checker can itself be local in a testbed or on a team VM.
        expected = (200, 403)
    else:
        expected = (403,) if kind in ('protected', 'protected_post') else (200,)
    if status not in expected:
        raise RuntimeError('public service operation failed')
    if kind == 'html':
        if b'guest' not in data:
            raise RuntimeError('unexpected public page')
    else:
        try:
            if not isinstance(json.loads(data), dict):
                raise ValueError('not an object')
        except (ValueError, UnicodeError):
            raise RuntimeError('invalid public response')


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
            public_check(base, challenge_id)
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
    except RuntimeError:
        return MUMBLE
    except (KeyError, ValueError, TypeError, IndexError, json.JSONDecodeError):
        return CHECK_FAILED


if __name__ == "__main__":
    sys.exit(main())
