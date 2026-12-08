#!/usr/bin/env python3
"""ForcAD-style check/put/get/prune agent for the Pwn and Rev challenge services.

Runs on the trusted checker VM. Request JSON on stdin: {task, action, ip, flag?}.
Config JSON: {"timeout": 4, "teams": {ip: {"host", "agent_port", "token",
"ports": {task: port}}}}. The flag is placed through flag_agent.py on the team VM.
Functional CHECK never reads or needs a flag; Rev GET also proves the live
service still validates all four layers and returns the stored flag.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import socket
import sys

UP, CORRUPT, MUMBLE, DOWN, CHECK_FAILED = 101, 102, 103, 104, 110
HERE = Path(__file__).resolve().parent
TARGETS = {'veighty_machinery': 'veighty', 'treasury': 'treasury', 'string_cheese': 'rev'}
DEFAULT_PORTS = {'veighty_machinery': 31337, 'treasury': 31338, 'string_cheese': 31339}


def rev_answers():
    spec = importlib.util.spec_from_file_location('rev_reference', HERE / 'rev/string-cheese/reference.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.answers()


def read_until(sock, marker, limit=8192):
    data = b''
    while marker not in data and len(data) < limit:
        chunk = sock.recv(4096)
        if not chunk:
            break
        data += chunk
    return data


def rev_session(host, port, timeout):
    """Feed the four reference answers; return everything the service printed."""
    with socket.create_connection((host, port), timeout=timeout) as sock:
        sock.settimeout(timeout)
        sock.sendall(('\n'.join(rev_answers()) + '\n').encode())
        data = b''
        while len(data) < 8192:
            try:
                chunk = sock.recv(4096)
            except socket.timeout:
                break
            if not chunk:
                break
            data += chunk
        return data.decode('utf-8', 'replace')


def agent_call(team, timeout, **request):
    with socket.create_connection((team.get('host'), team['agent_port']), timeout=timeout) as sock:
        sock.settimeout(timeout)
        sock.sendall(json.dumps({'token': team['token'], **request}).encode() + b'\n')
        data = read_until(sock, b'\n')
    return json.loads(data)


def functional(task, host, port, timeout, *, empty_vault=False):
    if task == 'string_cheese':
        response = rev_session(host, port, timeout)
        expected = 'vault format error' if empty_vault else 'Vault opened'
        if expected not in response:
            raise ValueError('rev layers rejected reference answers')
        return
    with socket.create_connection((host, port), timeout=timeout) as sock:
        sock.settimeout(timeout)
        if not sock.recv(256):
            raise ValueError('empty banner')


def run(payload, config):
    task, action, ip = (payload.get(k) for k in ('task', 'action', 'ip'))
    if task not in TARGETS or action not in ('check', 'put', 'get', 'prune') or ip not in config['teams']:
        return {'status': CHECK_FAILED, 'public': 'Invalid checker request', 'private': ''}
    team = config['teams'][ip]
    host = team.get('host', ip)
    port = team.get('ports', DEFAULT_PORTS).get(task, DEFAULT_PORTS[task])
    timeout = config.get('timeout', 4)
    try:
        if action == 'prune':
            if not agent_call(team, timeout, op='prune', target=TARGETS[task]).get('ok'):
                raise ValueError('flag cleanup rejected')
            return {'status': UP, 'public': 'Tick flag removed', 'private': ''}
        flag = payload.get('flag')
        if action == 'put':
            # Place first: a fresh tick may have no flag file yet, which Rev needs to open.
            if not agent_call(team, timeout, op='put', target=TARGETS[task], flag=flag).get('ok'):
                raise ValueError('flag placement rejected')
        empty_vault = False
        if task == 'string_cheese' and action == 'check':
            stored = agent_call(team, timeout, op='get', target=TARGETS[task])
            empty_vault = stored.get('ok') is True and stored.get('flag') == ''
        functional(task, host, port, timeout, empty_vault=empty_vault)
        if action == 'check':
            return {'status': UP, 'public': 'Service UP', 'private': ''}
        stored = agent_call(team, timeout, op='get', target=TARGETS[task])
        if stored.get('flag') != flag:
            return {'status': CORRUPT, 'public': 'Stored flag unavailable', 'private': ''}
        if task == 'string_cheese' and flag not in rev_session(host, port, timeout):
            return {'status': CORRUPT, 'public': 'Service does not serve current flag', 'private': ''}
        return {'status': UP, 'public': 'Flag intact', 'private': ''}
    except (ConnectionError, TimeoutError, socket.timeout, OSError):
        return {'status': DOWN, 'public': 'Service unreachable', 'private': ''}
    except (ValueError, KeyError, TypeError):
        return {'status': MUMBLE, 'public': 'Invalid service response', 'private': ''}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', required=True)
    args = parser.parse_args()
    try:
        config = json.loads(Path(args.config).read_text())
        result = run(json.loads(sys.stdin.buffer.read(65537)), config)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        result = {'status': CHECK_FAILED, 'public': 'Checker configuration unavailable', 'private': ''}
    print(json.dumps(result))


if __name__ == '__main__':
    main()
