"""Read the immutable, operator-managed dynamic checker registry."""

import json
import os
from pathlib import Path
import re
import stat

ROOT = Path(os.environ.get('MEKO_DYNAMIC_CHECKER_ROOT', '/checkers/dynamic'))
IDENTITY = re.compile(r'^[a-z0-9]+(?:[._-][a-z0-9]+)*$')
VERSION = re.compile(r'^[0-9]+\.[0-9]+\.[0-9]+(?:-[a-zA-Z0-9.-]+)?$')
DIGEST = re.compile(r'^[0-9a-f]{64}$')
LABS = {'full_rounds', 'full_rounds_crypto'}


def load():
    file = ROOT / 'registry.json'
    if ROOT.is_symlink():
        raise ValueError('Unsafe dynamic checker registry path')
    if not file.exists():
        return {'schema_version': 1, 'challenges': {}}
    if file.is_symlink():
        raise ValueError('Unsafe dynamic checker registry path')
    info = file.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > 4 * 1024 * 1024 or info.st_mode & 0o022:
        raise ValueError('Unsafe dynamic checker registry')
    data = json.loads(file.read_text(encoding='utf8'))
    if not isinstance(data, dict) or data.get('schema_version') != 1 or not isinstance(data.get('challenges'), dict):
        raise ValueError('Invalid dynamic checker registry')
    for challenge_id, entry in data['challenges'].items():
        if (not IDENTITY.fullmatch(challenge_id) or not isinstance(entry, dict) or
                entry.get('lab') not in LABS or not isinstance(entry.get('versions'), dict)):
            raise ValueError('Invalid dynamic checker entry')
        for version, release in entry['versions'].items():
            if not VERSION.fullmatch(version) or not isinstance(release, dict) or not DIGEST.fullmatch(release.get('digest', '')):
                raise ValueError('Invalid dynamic checker release')
            expected = f'releases/{challenge_id}/{version}/{release["digest"]}/checker.py'
            if (release.get('checker') != expected or
                    release.get('secret') != f'private/{challenge_id}/{version}.json' or
                    not DIGEST.fullmatch(release.get('checker_sha256', ''))):
                raise ValueError('Invalid dynamic checker path')
        selected = entry.get('active_version')
        if selected is not None and selected not in entry['versions']:
            raise ValueError('Active checker version missing')
    return data


def active_for_lab(lab):
    if lab not in LABS:
        return []
    registry = load()
    return [
        {'id': challenge_id, 'version': entry['active_version'],
         'path': f'/checkers/dynamic/launchers/{challenge_id}.py',
         'name': f'{lab}/{challenge_id}'}
        for challenge_id, entry in sorted(registry['challenges'].items())
        if entry['lab'] == lab and entry.get('active_version')
    ]


def paths_for_settings(settings):
    prefix = settings.get('prefix')
    lab = 'full_rounds_crypto' if prefix == '/checkers/full_rounds_crypto/' else 'full_rounds' if prefix == '/checkers/full_rounds/' else None
    return [item['path'] for item in active_for_lab(lab)] if lab else []


def all_paths_for_settings(settings):
    prefix = settings.get('prefix')
    lab = 'full_rounds_crypto' if prefix == '/checkers/full_rounds_crypto/' else 'full_rounds' if prefix == '/checkers/full_rounds/' else None
    if not lab:
        return []
    return [f'/checkers/dynamic/launchers/{challenge_id}.py'
            for challenge_id, entry in sorted(load()['challenges'].items()) if entry['lab'] == lab]


def id_for_path(path):
    prefix = '/checkers/dynamic/launchers/'
    if isinstance(path, str) and path.startswith(prefix) and path.endswith('.py'):
        challenge_id = path[len(prefix):-3]
        return challenge_id if IDENTITY.fullmatch(challenge_id) else None
    return None
