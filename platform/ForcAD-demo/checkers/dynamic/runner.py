#!/usr/bin/python3
"""ForcAD CLI adapter: dispatch check/put/get to a pinned checker release."""

import hashlib
import hmac
import ctypes
import json
import os
from pathlib import Path
import re
import resource
import selectors
import signal
import stat
import subprocess
import sys
import time

ROOT = Path(os.environ.get('MEKO_DYNAMIC_CHECKER_ROOT', '/checkers/dynamic'))
ID = re.compile(r'^[a-z0-9]+(?:[._-][a-z0-9]+)*$')
VER = re.compile(r'^[0-9]+\.[0-9]+\.[0-9]+(?:-[a-zA-Z0-9.-]+)?$')
GOOD = {101, 102, 103, 104, 110}
MAX_OUTPUT = 16384
CHECKER_TIMEOUT_SECONDS = 25


def _limit_child(challenge_id):
    if ctypes.CDLL(None).prctl(38, 1, 0, 0, 0) != 0:  # PR_SET_NO_NEW_PRIVS
        raise OSError('cannot restrict checker privileges')
    for kind, limit in ((resource.RLIMIT_CPU, 10), (resource.RLIMIT_AS, 256 * 1024 * 1024),
                        (resource.RLIMIT_FSIZE, 1024 * 1024), (resource.RLIMIT_NOFILE, 64),
                        (resource.RLIMIT_NPROC, 128),
                        (resource.RLIMIT_CORE, 0)):
        soft, hard = resource.getrlimit(kind)
        value = min(limit, hard) if hard != resource.RLIM_INFINITY else limit
        resource.setrlimit(kind, (value, value))
    if os.geteuid() == 0:
        import hashlib
        uid = 20000 + int(hashlib.sha256(challenge_id.encode()).hexdigest()[:8], 16) % 40000
        os.setgroups([])
        os.setgid(uid)
        os.setuid(uid)


def load(challenge_id):
    if not ID.fullmatch(challenge_id):
        raise ValueError('invalid challenge ID')
    registry_path = ROOT / 'registry.json'
    trusted_file(registry_path, max_size=4 * 1024 * 1024)
    data = json.loads(registry_path.read_text(encoding='utf8'))
    if data.get('schema_version') != 1:
        raise ValueError('invalid checker registry')
    entry = data['challenges'][challenge_id]
    if not isinstance(entry.get('versions'), dict):
        raise ValueError('invalid checker versions')
    return entry


def trusted_file(path, *, private=False, max_size=16 * 1024 * 1024):
    root = ROOT.absolute()
    if root.is_symlink() or not root.is_dir():
        raise ValueError('unsafe checker root')
    try:
        relative = path.absolute().relative_to(root)
    except ValueError as error:
        raise ValueError('checker path escapes root') from error
    current = root
    for index, part in enumerate(relative.parts):
        current = current / part
        try:
            info = current.lstat()
        except FileNotFoundError as error:
            raise ValueError('checker release or secret missing') from error
        if stat.S_ISLNK(info.st_mode) or info.st_mode & 0o022:
            raise ValueError('unsafe checker path permissions')
        final = index == len(relative.parts) - 1
        if final:
            if not stat.S_ISREG(info.st_mode) or info.st_size > max_size:
                raise ValueError('unsafe checker file')
            if private and (stat.S_IMODE(info.st_mode) & 0o077 or info.st_uid != os.geteuid()):
                raise ValueError('unsafe checker secret permissions')
        elif not stat.S_ISDIR(info.st_mode):
            raise ValueError('unsafe checker path component')
    return path


def release(challenge_id, entry, version):
    if not VER.fullmatch(version):
        raise ValueError('invalid checker version')
    saved = entry['versions'][version]
    digest = saved['digest']
    if not re.fullmatch(r'[0-9a-f]{64}', digest):
        raise ValueError('invalid checker digest')
    expected = f'releases/{challenge_id}/{version}/{digest}/checker.py'
    secret = f'private/{challenge_id}/{version}.json'
    if saved.get('checker') != expected or saved.get('secret') != secret:
        raise ValueError('invalid checker release path')
    checker_path = ROOT / expected
    secret_path = ROOT / secret
    trusted_file(checker_path)
    trusted_file(secret_path, private=True, max_size=4096)
    if hashlib.sha256(checker_path.read_bytes()).hexdigest() != saved.get('checker_sha256'):
        raise ValueError('checker release integrity failure')
    config = json.loads(secret_path.read_text(encoding='utf8'))
    if not isinstance(config.get('checker_key'), str) or len(config['checker_key']) < 24 or not isinstance(config.get('port'), int) or not 1 <= config['port'] <= 65535:
        raise ValueError('invalid checker secret config')
    return saved, checker_path, config


def invoke(checker_path, config, challenge_id, args):
    env = {'PATH': '/usr/local/bin:/usr/bin:/bin', 'LANG': 'C.UTF-8',
           'CHALLENGE_ID': challenge_id, 'CHECKER_KEY': config['checker_key'],
           'CHALLENGE_PORT': str(config['port'])}
    with subprocess.Popen([sys.executable, str(checker_path), *args], env=env,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          cwd='/tmp', preexec_fn=lambda: _limit_child(challenge_id), start_new_session=True) as child:
        output = {child.stdout: bytearray(), child.stderr: bytearray()}
        deadline = time.monotonic() + CHECKER_TIMEOUT_SECONDS
        with selectors.DefaultSelector() as selector:
            for stream in output:
                selector.register(stream, selectors.EVENT_READ)
            try:
                while selector.get_map():
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise subprocess.TimeoutExpired(child.args, CHECKER_TIMEOUT_SECONDS)
                    for key, _ in selector.select(remaining):
                        chunk = os.read(key.fd, 4096)
                        if not chunk:
                            selector.unregister(key.fileobj)
                        else:
                            output[key.fileobj].extend(chunk)
                            if len(output[key.fileobj]) > MAX_OUTPUT:
                                raise ValueError('checker output limit')
                remaining = deadline - time.monotonic()
                child.wait(timeout=max(0.01, remaining))
            except Exception:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                child.wait()
                raise
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        stdout, stderr = bytes(output[child.stdout]), bytes(output[child.stderr])
    if child.returncode not in GOOD:
        raise ValueError('invalid checker verdict')
    return subprocess.CompletedProcess(child.args, child.returncode, stdout, stderr)


def dispatch(challenge_id, argv):
    if len(argv) < 2 or argv[0] not in ('check', 'put', 'get'):
        raise ValueError('invalid checker action')
    action, ip = argv[:2]
    entry = load(challenge_id)
    if action == 'check':
        if len(argv) != 2 or not entry.get('active_version'):
            raise ValueError('checker inactive or invalid args')
        version = entry['active_version']
        _, checker, config = release(challenge_id, entry, version)
        result = invoke(checker, config, challenge_id, argv)
        return result.returncode, result.stdout.decode('utf8', 'replace').strip()[:1024], ''
    if len(argv) != 5:
        raise ValueError('put/get requires locator, flag and vuln')
    locator, flag, vuln = argv[2:]
    if action == 'put':
        version = entry.get('active_version')
        if not version:
            raise ValueError('checker inactive')
        saved, checker, config = release(challenge_id, entry, version)
        context = json.loads(locator)
        if (not isinstance(context, dict) or not isinstance(context.get('tick'), int) or
                not 1 <= context['tick'] <= 30 or not isinstance(context.get('epoch'), int) or
                context.get('challenge_id') != challenge_id):
            raise ValueError('missing flag placement context')
        result = invoke(checker, config, challenge_id, argv)
        if flag.encode() in result.stdout:
            raise ValueError('checker public output leaks flag')
        if result.returncode != 101:
            return result.returncode, result.stdout.decode('utf8', 'replace').strip()[:1024], ''
        child_locator = json.loads(result.stderr)
        if not isinstance(child_locator, dict) or not child_locator:
            raise ValueError('checker did not return locator')
        if flag in json.dumps(child_locator):
            raise ValueError('checker locator leaks flag')
        envelope = {'challenge_id': challenge_id, 'version': version, 'digest': saved['digest'],
                    'ip': ip, 'tick': context['tick'], 'epoch': context['epoch'],
                    'flag_hash': hashlib.sha256(flag.encode()).hexdigest(), 'locator': child_locator}
        envelope['mac'] = hmac.new(config['checker_key'].encode(),
                                   json.dumps(envelope, sort_keys=True, separators=(',', ':')).encode(),
                                   hashlib.sha256).hexdigest()
        private = json.dumps(envelope, separators=(',', ':'))
        if len(private.encode()) > 1024:
            raise ValueError('flag locator exceeds ForcAD limit')
        return 101, result.stdout.decode('utf8', 'replace').strip()[:1024] or 'OK', private
    envelope = json.loads(locator)
    if (not isinstance(envelope, dict) or envelope.get('challenge_id') != challenge_id or
            envelope.get('ip') != ip or not isinstance(envelope.get('tick'), int) or
            not isinstance(envelope.get('epoch'), int) or
            envelope.get('flag_hash') != hashlib.sha256(flag.encode()).hexdigest() or
            not isinstance(envelope.get('locator'), dict)):
        raise ValueError('flag locator context mismatch')
    version = envelope.get('version')
    saved, checker, config = release(challenge_id, entry, version)
    if saved['digest'] != envelope.get('digest'):
        raise ValueError('checker release mismatch')
    signed = {key: value for key, value in envelope.items() if key != 'mac'}
    expected_mac = hmac.new(config['checker_key'].encode(),
                            json.dumps(signed, sort_keys=True, separators=(',', ':')).encode(),
                            hashlib.sha256).hexdigest()
    if not isinstance(envelope.get('mac'), str) or not hmac.compare_digest(envelope['mac'], expected_mac):
        raise ValueError('flag locator signature mismatch')
    result = invoke(checker, config, challenge_id, ['get', ip, json.dumps(envelope['locator']), flag, vuln])
    if flag.encode() in result.stdout:
        raise ValueError('checker public output leaks flag')
    return result.returncode, result.stdout.decode('utf8', 'replace').strip()[:1024], ''


def main(challenge_id, argv=None):
    try:
        status, public, private = dispatch(challenge_id, list(sys.argv[1:] if argv is None else argv))
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError, subprocess.TimeoutExpired):
        status, public, private = 110, 'Dynamic checker failed', ''
    print(public)
    if private:
        print(private, file=sys.stderr)
    return status


if __name__ == '__main__':
    sys.exit(main(Path(__file__).stem))
