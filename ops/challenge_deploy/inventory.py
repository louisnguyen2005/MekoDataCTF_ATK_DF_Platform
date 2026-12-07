"""Pool SSH inventory with pinned host keys and a restricted generated config."""

from dataclasses import dataclass
import os
from pathlib import Path
import re
import tempfile

TARGET = re.compile(r'^team(?:[1-9]|10)$')
HOST = re.compile(r'^[a-zA-Z0-9_.:-]+$')
USER = re.compile(r'^[a-zA-Z_][a-zA-Z0-9_.-]*$')


@dataclass(frozen=True)
class Entry:
    alias: str
    hostname: str
    user: str
    port: int
    jump: str | None


def parse(config_path):
    entries = {}
    aliases = []
    options = {}

    def save():
        if not aliases:
            return
        hostname = options.get('hostname', aliases[0])
        user = options.get('user', '')
        port = int(options.get('port', '22'))
        jump = options.get('proxyjump')
        if not HOST.fullmatch(hostname) or not USER.fullmatch(user) or not 1 <= port <= 65535:
            raise ValueError('invalid SSH host entry')
        if jump and not re.fullmatch(r'[a-zA-Z0-9_.@:-]+', jump):
            raise ValueError('unsafe ProxyJump')
        for alias in aliases:
            if HOST.fullmatch(alias):
                entries[alias] = Entry(alias, hostname, user, port, jump)

    for line in Path(config_path).read_text(encoding='utf8').splitlines():
        line = line.split('#', 1)[0].strip()
        if not line:
            continue
        key, _, value = line.partition(' ')
        key = key.lower()
        value = value.strip()
        if key == 'host':
            save()
            aliases = value.split()
            options = {}
        elif key in ('hostname', 'user', 'port', 'proxyjump') and aliases:
            options[key] = value
    save()
    return entries


def validate(config_path, known_hosts_path, key_path, targets):
    if any(char in str(value) for value in (config_path, known_hosts_path, key_path) for char in ('\n', '\r', '"')):
        raise ValueError('unsafe SSH file path')
    entries = parse(config_path)
    targets = list(dict.fromkeys(targets))
    if not targets or len(targets) > 10 or any(not TARGET.fullmatch(target) or target not in entries for target in targets):
        raise ValueError('invalid team VM targets')
    key = Path(key_path).expanduser()
    if not key.is_file() or key.is_symlink() or key.stat().st_mode & 0o077 or key.stat().st_uid not in (os.getuid(), 0):
        raise ValueError('SSH private key missing or permissions exceed 0600')
    known = Path(known_hosts_path)
    if not known.is_file() or known.is_symlink():
        raise ValueError('pinned known-hosts file missing')
    pinned = set()
    for line in known.read_text(encoding='utf8').splitlines():
        if not line or line.startswith('#'):
            continue
        pinned.update(line.split()[0].split(','))
    required = set()
    for target in targets:
        entry = entries[target]
        if entry.jump is None:
            raise ValueError(f'{target} requires a management jump host')
        required.add(entry.hostname if entry.port == 22 else f'[{entry.hostname}]:{entry.port}')
        jump = entry.jump.rsplit('@', 1)[-1]
        for _ in range(3):
            hop = entries.get(jump)
            if not hop:
                if not HOST.fullmatch(jump):
                    raise ValueError('invalid management jump host')
                required.add(jump)
                break
            required.add(hop.hostname if hop.port == 22 else f'[{hop.hostname}]:{hop.port}')
            if not hop.jump:
                break
            jump = hop.jump.rsplit('@', 1)[-1]
    missing = sorted(required - pinned)
    if missing:
        raise ValueError('host keys not pinned: ' + ', '.join(missing))
    return entries


def secure_config(config_path, known_hosts_path, key_path, targets):
    entries = validate(config_path, known_hosts_path, key_path, targets)
    directory = Path(tempfile.mkdtemp(prefix='meko-challenge-ssh-'))
    os.chmod(directory, 0o700)
    output = directory / 'config'
    lines = []
    for alias, entry in entries.items():
        lines.extend([
            f'Host {alias}', f'  HostName {entry.hostname}', f'  User {entry.user}',
            f'  Port {entry.port}', f'  IdentityFile "{Path(key_path).expanduser()}"',
            f'  UserKnownHostsFile "{Path(known_hosts_path).resolve()}"',
            '  GlobalKnownHostsFile /dev/null', '  StrictHostKeyChecking yes',
            '  IdentitiesOnly yes', '  BatchMode yes', '  ForwardAgent no',
            '  PermitLocalCommand no', '  ControlMaster no',
        ])
        if entry.jump:
            lines.append(f'  ProxyJump {entry.jump}')
    output.write_text('\n'.join(lines) + '\n', encoding='utf8')
    output.chmod(0o600)
    return output
