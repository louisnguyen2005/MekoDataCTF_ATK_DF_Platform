#!/usr/bin/env python3
"""ForcAD CLI: check IP | put IP flag_id flag vuln | get IP private flag vuln."""
import json
import os
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

UP, CORRUPT, MUMBLE, DOWN, CHECK_FAILED = 101, 102, 103, 104, 110
def main():
    try:
        action, ip = sys.argv[1:3]
        mode = os.environ.get('CHALLENGE_MODE', 'catalog')
        port = int(os.environ.get('CHALLENGE_PORT', '8080'))
        key = os.environ['CHECKER_KEY']
        if mode not in ('catalog', 'archive', 'ledger', 'xss', 'idor') or len(key) < 24:
            raise ValueError('configuration')
        base = f'http://{ip}:{port}/challenges/{mode}'
        def request(path, body=None):
            data = json.dumps(body).encode() if body is not None else None
            req = Request(base + path, data=data, headers={'X-Checker-Key': key, 'Content-Type': 'application/json'})
            with urlopen(req, timeout=5) as response:
                return json.loads(response.read(65536))
        if action == 'check' and len(sys.argv) == 3:
            if request('/health') != {'status': 'ok', 'mode': mode}:
                raise ValueError('unexpected health')
            if mode in ('catalog', 'archive', 'ledger'):
                request('/search?q=ordinary-search')
            elif mode == 'xss':
                with urlopen(base + '/render?q=ordinary-search', timeout=5) as response:
                    if response.status != 200: raise ValueError('render failed')
            else:
                try:
                    with urlopen(base + '/profiles/00000000000000000000000000000000', timeout=5) as response:
                        raise ValueError('profile lookup failed')
                except HTTPError as response:
                    if response.code != 404: raise
        elif action == 'put' and len(sys.argv) == 6:
            result = request('/records', {'flag': sys.argv[4]})
            print(json.dumps({'id': result['id']}), file=sys.stderr)
        elif action == 'get' and len(sys.argv) == 6:
            locator = json.loads(sys.argv[3])
            if request('/records/' + locator['id'])['flag'] != sys.argv[4]:
                print('Flag mismatch'); return CORRUPT
        else:
            raise ValueError('arguments')
        print('OK'); return UP
    except HTTPError as exc:
        print('Service request failed'); return CORRUPT if sys.argv[1] == 'get' and exc.code == 404 else MUMBLE
    except (URLError, TimeoutError, OSError):
        print('Service unreachable'); return DOWN
    except (KeyError, ValueError, TypeError, IndexError, json.JSONDecodeError):
        print('Checker configuration or response error'); return CHECK_FAILED

if __name__ == '__main__':
    sys.exit(main())
