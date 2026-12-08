#!/usr/bin/env python3
"""Start an already staged HTTP gallery release on a team VM.

The configuration is an operator-owned JSON file, never part of the package.
This command does not register or enable the checker in ForcAD.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import stat
import subprocess
import time
from urllib.request import urlopen

import agent


def docker(*args, check=True):
    result = subprocess.run(['docker', *map(str, args)], stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, timeout=300)
    if check and result.returncode:
        raise RuntimeError('docker operation failed: ' + result.stderr[-600:])
    return result


def configuration(path):
    p = Path(path)
    info = p.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077 or info.st_uid != os.geteuid():
        raise ValueError('configuration must be owner-only and owned by the operator')
    value = json.loads(p.read_text())
    if not isinstance(value, dict) or not isinstance(value.get('checker_key'), str) or len(value['checker_key']) < 24:
        raise ValueError('checker_key must contain at least 24 characters')
    if not isinstance(value.get('port'), int) or not 1 <= value['port'] <= 65535:
        raise ValueError('invalid port')
    if not isinstance(value.get('team_key', ''), str):
        raise ValueError('invalid team key')
    return value


def run(challenge, config):
    if not agent.ID.fullmatch(challenge) or not challenge.startswith(('web.', 'crypto.')):
        raise ValueError('only HTTP web and crypto gallery releases are supported')
    state = agent.run('status', challenge)['current']
    if not state:
        raise ValueError('no staged release')
    directory = agent.release_dir(challenge, state['digest'])
    archive = (directory / 'package.gz').read_bytes()
    files = agent.unpack_package(archive, challenge, state['version'], state['digest'])
    if 'service/Dockerfile' not in files or 'service/service.py' not in files:
        raise ValueError('release is not a supported HTTP gallery package')
    source = directory / 'service'
    actual = {p.relative_to(directory).as_posix(): p for p in source.rglob('*') if p.is_file()}
    expected = {name: content for name, content in files.items() if name.startswith('service/')}
    if set(actual) != set(expected) or any(p.is_symlink() or p.read_bytes() != expected[name] for name, p in actual.items()):
        raise ValueError('staged service files do not match the immutable archive')
    manifest = json.loads(files['manifest.json'])
    category = manifest.get('category')
    if category not in ('web', 'crypto') or not challenge.startswith(category + '.'):
        raise ValueError('category mismatch')
    if category == 'crypto' and len(config.get('team_key', '')) < 16:
        raise ValueError('crypto requires an independent team_key')
    # Derive names rather than accepting container or mount paths from a package.
    name = 'meko-challenge-' + hashlib.sha256(challenge.encode()).hexdigest()[:20]
    image = name + ':' + state['digest'][:16]
    data = name + '-data'
    docker('build', '-t', image, directory / 'service')
    if docker('inspect', name, check=False).returncode == 0:
        raise ValueError('container already exists; remove it explicitly before activation')
    inner = 8080 if category == 'web' else 8091
    envfile = directory.parent.parent / 'runtime.env'
    fd = os.open(envfile, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, 'w') as out:
            for key, value in {'CHALLENGE_ID': challenge, 'CHECKER_KEY': config['checker_key'],
                               'TEAM_KEY': config.get('team_key', '')}.items():
                if '\n' in value or '\r' in value: raise ValueError('invalid environment value')
                out.write(f'{key}={value}\n')
        docker('run', '-d', '--name', name, '--label', 'meko.challenge=' + challenge,
               '--restart', 'unless-stopped', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges',
               '--pids-limit', '128', '--memory', '512m', '--cpus', '1',
               '--env-file', envfile, '-v', f'{data}:/data', '-p', f"{config['port']}:{inner}", image)
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            try:
                with urlopen(f"http://127.0.0.1:{config['port']}/health", timeout=2) as response:
                    if json.load(response).get('challenge') == challenge:
                        return {'ok': True, 'challenge_id': challenge, 'digest': state['digest'], 'container': name}
            except (OSError, ValueError):
                time.sleep(.5)
        raise RuntimeError('service did not become healthy')
    except Exception:
        docker('rm', '-f', name, check=False)
        raise
    finally:
        envfile.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('challenge'); parser.add_argument('--config', required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.challenge, configuration(args.config))))


if __name__ == '__main__':
    main()
