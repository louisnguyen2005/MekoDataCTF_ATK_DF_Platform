#!/usr/bin/env python3
"""Authenticated per-tick flag writer for the Pwn/Rev challenge containers.

The challenge containers mount flag files read-only. This agent runs on the team VM,
owns the files, and lets the trusted checker place/read the current tick flag.
Files are rewritten in place so Docker bind mounts observe the new value.
Protocol: one JSON object per line, {"token", "op": "put"|"get"|"prune", "target", "flag"?}.
"""
import argparse
import hmac
import json
import os
import re
import socketserver
import threading
from pathlib import Path

FLAG_RE = re.compile(r'^MekoDataCTF\{[A-Za-z0-9_\-]{1,128}\}$')
LOCK = threading.Lock()


def handle(request, config):
    token = request.get('token')
    if not isinstance(token, str) or not hmac.compare_digest(token, config['token']):
        return {'ok': False, 'error': 'forbidden'}
    target = request.get('target')
    path = config['targets'].get(target) if isinstance(target, str) else None
    if path is None:
        return {'ok': False, 'error': 'unknown_target'}
    path = Path(path)
    if request.get('op') == 'prune':
        with LOCK:
            if path.exists():
                path.chmod(0o600)
            with open(path, 'w', encoding='ascii') as handle_:
                handle_.truncate()
                handle_.flush()
            uid = config.get('uid')
            gid = config.get('gid')
            if uid is not None or gid is not None:
                os.chown(path, -1 if uid is None else int(uid), -1 if gid is None else int(gid))
            path.chmod(int(config.get('mode', 0o444)))
        return {'ok': True}
    if request.get('op') == 'put':
        flag = request.get('flag')
        if not isinstance(flag, str) or not FLAG_RE.match(flag):
            return {'ok': False, 'error': 'bad_flag'}
        with LOCK:
            if path.exists():
                path.chmod(0o600)
            with open(path, 'r+' if path.exists() else 'w', encoding='ascii') as handle_:
                handle_.seek(0)
                handle_.truncate()
                handle_.write(flag + '\n')
                handle_.flush()
            uid = config.get('uid')
            gid = config.get('gid')
            if uid is not None or gid is not None:
                os.chown(path, -1 if uid is None else int(uid), -1 if gid is None else int(gid))
            path.chmod(int(config.get('mode', 0o444)))
        return {'ok': True}
    if request.get('op') == 'get':
        try:
            with LOCK:
                return {'ok': True, 'flag': path.read_text(encoding='ascii').strip()}
        except OSError:
            return {'ok': False, 'error': 'unavailable'}
    return {'ok': False, 'error': 'bad_op'}


def make_server(config, host='127.0.0.1', port=0):
    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            self.request.settimeout(5)
            try:
                response = handle(json.loads(self.rfile.readline(8192)), config)
            except (ValueError, TypeError, OSError):
                response = {'ok': False, 'error': 'bad_request'}
            try:
                self.wfile.write(json.dumps(response).encode() + b'\n')
            except OSError:
                pass

    class Server(socketserver.ThreadingTCPServer):
        allow_reuse_address = True
        daemon_threads = True
        block_on_close = False
        request_queue_size = 32

        def __init__(self, address, handler):
            self.slots = threading.BoundedSemaphore(16)
            super().__init__(address, handler)

        def process_request(self, request, client_address):
            if not self.slots.acquire(blocking=False):
                request.close()
                return
            try:
                super().process_request(request, client_address)
            except BaseException:
                self.slots.release()
                request.close()
                raise

        def process_request_thread(self, request, client_address):
            try:
                super().process_request_thread(request, client_address)
            finally:
                self.slots.release()

    return Server((host, port), Handler)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', required=True, type=Path)
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=9021)
    args = parser.parse_args()
    config = json.loads(args.config.read_text())
    if len(config.get('token', '')) < 16 or not config.get('targets'):
        parser.error('config needs a token (>=16 chars) and targets')
    make_server(config, args.host, args.port).serve_forever()


if __name__ == '__main__':
    main()
