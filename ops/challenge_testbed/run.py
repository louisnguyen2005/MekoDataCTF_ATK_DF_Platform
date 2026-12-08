#!/usr/bin/env python3
"""Run isolated challenge lifecycle, checker, scoring, network and load checks."""

import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import uuid

REPO = Path(__file__).resolve().parents[2]
TEAMS = ('127.0.0.2', '127.0.0.3')
CHECKER_KEY = 'testbed-checker-key-not-for-production-123456'
TEAM_KEY = 'testbed-team-key-not-for-production-123456'


def run(command, *, env=None, capture=False):
    return subprocess.run([str(part) for part in command], cwd=REPO, env=env,
                          check=False, text=True, stdout=subprocess.PIPE if capture else None,
                          stderr=subprocess.PIPE if capture else None)


def require(command, *, env=None, capture=False):
    result = run(command, env=env, capture=capture)
    if result.returncode:
        if capture:
            sys.stderr.write(result.stderr)
        raise RuntimeError(f"command exited {result.returncode}: {' '.join(map(str, command))}")
    return result.stdout.strip() if capture else ''


def host_port_for_all(ips):
    for _ in range(100):
        sockets = []
        try:
            for ip in ips:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.bind((ip, 0 if not sockets else sockets[0].getsockname()[1]))
                sockets.append(sock)
            return sockets[0].getsockname()[1]
        except OSError:
            pass
        finally:
            for sock in sockets:
                sock.close()
    raise RuntimeError('could not reserve a local port on the test interfaces')


def image_build(tag, path):
    require(['docker', 'build', '-t', tag, path])


def start_container(network, name, image, ip, host_port, container_port, challenge, key, team_key=None):
    command = ['docker', 'run', '-d', '--name', name, '--network', network,
               '-p', f'{ip}:{host_port}:{container_port}',
               '-e', f'CHALLENGE_ID={challenge}', '-e', f'CHECKER_KEY={key}']
    if team_key:
        command += ['-e', f'TEAM_KEY={team_key}']
    require(command + [image], capture=True)
    return name


def wait_postgres(name):
    for _ in range(60):
        result = run(['docker', 'exec', name, 'pg_isready', '-U', 'mekotest', '-d', 'mekotest'], capture=True)
        if result.returncode == 0:
            return
        time.sleep(.25)
    raise RuntimeError('isolated PostgreSQL did not become ready')


def main():
    identity = uuid.uuid4().hex[:8]
    network = f'meko-testbed-{identity}'
    web_image, crypto_image = f'meko-testbed-web:{identity}', f'meko-testbed-crypto:{identity}'
    postgres_name = f'meko-testbed-postgres-{identity}'
    containers = []
    try:
        require(['docker', 'network', 'create', network], capture=True)
        image_build(web_image, REPO / 'labs/challenge_library/web_extended')
        image_build(crypto_image, REPO / 'labs/challenge_library/crypto_suite')
        web_port = host_port_for_all(TEAMS)
        crypto_port = host_port_for_all(TEAMS)
        for index, ip in enumerate(TEAMS, start=1):
            containers.append(start_container(network, f'meko-testbed-web-{identity}-{index}',
                web_image, ip, web_port, 8080, 'web.ssti.vault', CHECKER_KEY))
            containers.append(start_container(network, f'meko-testbed-crypto-{identity}-{index}',
                crypto_image, ip, crypto_port, 8091, 'crypto.rsa.broadcast', CHECKER_KEY, TEAM_KEY))

        checker_env = {**os.environ, 'MEKO_TEST_SAMPLE_SERVICES': '1',
                       'MEKO_TEST_ENDPOINTS': ','.join(TEAMS),
                       'MEKO_TEST_CHECKER_KEY': CHECKER_KEY,
                       'MEKO_TEST_WEB_PORT': str(web_port),
                       'MEKO_TEST_CRYPTO_PORT': str(crypto_port), 'NO_PROXY': '*', 'no_proxy': '*'}
        print('\n[1/5] Dynamic checker and two-team, two-tick HTTP tests', flush=True)
        require([sys.executable, '-m', 'unittest', 'discover', '-s', 'ops/challenge_checker',
                 '-p', 'test_checker.py', '-v'])
        require([sys.executable, '-m', 'unittest', 'discover', '-s', 'ops/challenge_checker',
                 '-p', 'test_real_samples.py', '-v'], env=checker_env)

        print('\n[2/5] Challenge lifecycle and ten-VM network/load simulations', flush=True)
        require([sys.executable, '-m', 'unittest', 'discover', '-s', 'ops/challenge_deploy',
                 '-p', 'test_*.py', '-v'])

        print('\n[3/5] Website import, archive/restore and migration tests', flush=True)
        website = REPO / 'platform/MekoDataCTF_Website'
        with tempfile.TemporaryDirectory(prefix='meko-testbed-node-') as node_runtime, \
                tempfile.TemporaryDirectory(prefix='meko-testbed-website-') as node_workspace:
            shutil.copytree(website, node_workspace, dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns('node_modules', 'data', '.git', '.env', '.env.*'))
            (Path(node_workspace) / 'data').mkdir()
            require(['docker', 'run', '--rm', '--network', network,
                     '--user', f'{os.getuid()}:{os.getgid()}', '-e', 'HOME=/tmp',
                     '-v', f'{website}:/source:ro', '-v', f'{node_runtime}:/node-deps',
                     '-w', '/node-deps', 'node:26-trixie',
                     'sh', '-c',
                     'cp /source/package.json /source/package-lock.json /node-deps/ && '
                     'npm ci --omit=dev --no-audit --no-fund && '
                     'npm install-scripts approve better-sqlite3 --no-allow-scripts-pin && '
                     'npm rebuild better-sqlite3 --no-audit --no-fund'])
            require(['docker', 'run', '--rm', '--network', 'none',
                     '--user', f'{os.getuid()}:{os.getgid()}', '-e', 'HOME=/tmp',
                     '-v', f'{node_workspace}:/workspace',
                     '-v', f'{node_runtime}:/node-deps:ro', '-e', 'NODE_PATH=/node-deps/node_modules',
                     '-v', f'{REPO / "labs"}:/labs:ro', '-w', '/workspace', 'node:26-trixie',
                     'node', '--test', 'tests/challengeImport.test.js', 'tests/challengeAdminHttp.test.js',
                     'tests/packageCurrentSamples.test.js'])

        print('\n[4/5] Isolated PostgreSQL: multi-tick flags, expiry, SLA and scoreboard', flush=True)
        require(['docker', 'run', '-d', '--name', postgres_name, '--network', network,
                 '--network-alias', 'test-postgres', '-e', 'POSTGRES_USER=mekotest',
                 '-e', 'POSTGRES_PASSWORD=testonly', '-e', 'POSTGRES_DB=mekotest',
                 'postgres:16.15-alpine'], capture=True)
        containers.append(postgres_name)
        wait_postgres(postgres_name)
        backend = REPO / 'platform/ForcAD-demo/backend'
        checkers = REPO / 'platform/ForcAD-demo/checkers'
        forcad_image = 'forcad-demo-admin-api'
        require(['docker', 'image', 'inspect', forcad_image], capture=True)
        require(['docker', 'run', '--rm', '--network', network,
                 '-e', 'MEKO_TEST_POSTGRES_HOST=test-postgres', '-e', 'PYTHONDONTWRITEBYTECODE=1',
                 '-v', f'{backend}:/app:ro', '-v', f'{checkers}:/checkers:ro',
                 '-w', '/app', '--entrypoint', 'python', forcad_image, '-m', 'unittest',
                 'tests.test_dynamic_checker_wiring', 'tests.test_sla_scoring',
                 'tests.test_dynamic_flag_expiry', 'tests.test_dynamic_score_postgres', '-v'])

        print('\n[5/5] Testbed passed; no live ForcAD DB or CyberRange VM was used.', flush=True)
        return 0
    finally:
        for name in reversed(containers):
            run(['docker', 'rm', '-f', name], capture=True)
        run(['docker', 'network', 'rm', network], capture=True)
        run(['docker', 'image', 'rm', web_image, crypto_image], capture=True)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, RuntimeError) as error:
        print(f'Testbed failed: {type(error).__name__}: {error}', file=sys.stderr)
        sys.exit(1)
