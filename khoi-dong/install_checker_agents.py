#!/usr/bin/env python3
"""Install Web/Crypto checker agents for the configured pool without storing VM secrets locally."""
import json
from pathlib import Path
import re
import subprocess

import bridge_ssh
import cau_hinh


def main():
    config = cau_hinh.load()
    ssh_config = bridge_ssh.prepare_host_pool(
        config['SSH_CONFIG'], Path(cau_hinh.HERE) / 'logs' / 'ssh',
        Path(cau_hinh.HERE) / 'logs' / 'pools', strict=True)
    web_lab = json.loads((cau_hinh.ROOT / 'labs/full_rounds/lab.json').read_text())
    crypto_lab = json.loads((cau_hinh.ROOT / 'labs/full_rounds/round2/lab.json').read_text())
    web_teams, crypto_teams = {}, {}

    def ssh(host, command, content=None):
        result = subprocess.run(['ssh', '-F', str(ssh_config), '-o', 'BatchMode=yes',
                                 '-o', 'ConnectTimeout=8', host, command],
                                input=content, capture_output=True, timeout=55)
        if result.returncode:
            raise RuntimeError(f'{host}: SSH command failed (exit {result.returncode}).')
        return result.stdout

    for team in web_lab['teams']:
        name, ip = team['name'], team['ip']
        staff_env = ssh(name, 'sudo -n cat /etc/meko-boutique/staff.env').decode()
        match = re.fullmatch(r'MEKO_STAFF_PASSWORD=([^\r\n]+)\r?\n?', staff_env)
        if not match:
            raise RuntimeError(f'{name}: missing Web staff credential.')
        service = json.loads(ssh(name, 'sudo -n cat /etc/meko-crypto/service.json'))
        token = service.get('admin_token')
        if not isinstance(token, str) or not token:
            raise RuntimeError(f'{name}: missing Crypto service token.')
        web_teams[ip] = {'team': name, 'url': f'http://{ip}', 'staff_password': match.group(1)}
        crypto_teams[ip] = {'token': token}
        print(f'{name}: Web/Crypto credentials read from its own VM.')

    if {team['ip'] for team in crypto_lab['teams']} != set(web_teams):
        raise RuntimeError('Web and Crypto labs do not have the same team IPs.')

    ssh('checker', 'sudo -n install -d -m 0755 /opt/meko-checker /opt/crypto-checker')
    ssh('checker', 'sudo -n install -d -m 0700 /etc/meko-checker /etc/crypto-checker')

    def install(source, destination, mode):
        content = source.read_bytes()
        # Write to a sibling first so a failed transfer cannot leave a partial active file.
        staged = destination + '.new'
        ssh('checker', f'sudo -n tee {staged} >/dev/null && sudo -n chmod {mode} {staged} '
                       f'&& sudo -n mv {staged} {destination}', content)

    root = cau_hinh.ROOT / 'labs/full_rounds'
    for filename in ('agent.py', 'forcad.py', 'meko_checker.py'):
        install(root / 'checker' / filename, f'/opt/meko-checker/{filename}', '0644')
    for filename in ('agent.py', 'protocol.py'):
        install(root / 'round2/crypto_ad' / filename, f'/opt/crypto-checker/{filename}', '0644')
    install_config = lambda value, target: ssh(
        'checker', f'sudo -n tee {target}.new >/dev/null && sudo -n chmod 0600 {target}.new '
                   f'&& sudo -n mv {target}.new {target}',
        (json.dumps(value, separators=(',', ':')) + '\n').encode())
    install_config({'timeout': 5, 'teams': web_teams}, '/etc/meko-checker/config.json')
    install_config({'timeout': 4, 'teams': crypto_teams}, '/etc/crypto-checker/config.json')
    print('Installed both agents and per-team private configurations on checker VM.')


if __name__ == '__main__':
    main()
