"""Cầu nối cho nút "Bật bộ cờ" và "Collector" trong trang quản trị ForcAD.

Compose chạy cầu nối trong mạng điều khiển riêng. Khi chạy thủ công trên Linux,
cầu nối nghe ở địa chỉ gateway của Docker bridge để container quản trị gọi được.
Trên Windows/macOS, cầu nối nghe ở 127.0.0.1:18090. Cầu nối làm các việc cố định:
  - bật các container liên quan tới cờ (docker compose up -d ...)
  - bật / dừng collect_checker.py
  - định kỳ thử SSH tới máy chấm để báo trạng thái
Mọi yêu cầu phải kèm header X-Bridge-Token (mã trong platform/ForcAD-demo/backend/.host-bridge-token,
admin-api đọc được vì thư mục backend được gắn vào container). Trang quản trị gọi qua admin-api.

Bài và pool đọc qua cau_hinh.py. Parser dùng chung; file cấu hình và thư mục SSH được chọn theo hệ điều hành.
Chạy: pythonw khoi-dong/host_bridge.py  (hoặc cai-cau-noi.bat để tự bật khi đăng nhập Windows).
"""
from datetime import datetime
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cau_hinh  # noqa: E402
import procs     # noqa: E402  (tiến trình đa nền tảng: Linux + Windows)
import bridge_ssh  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FORCAD = ROOT / 'platform' / 'ForcAD-demo'
TOKEN_FILE = FORCAD / 'backend' / '.host-bridge-token'
COMPOSE_MODE = os.environ.get('MEKO_BRIDGE_MODE') == 'compose'
LOG_DIR = Path('/run/meko/state') if COMPOSE_MODE else HERE / 'logs'
COLLECTOR_LOG = LOG_DIR / 'collector.log'
BRIDGE_LOG = LOG_DIR / 'bridge.log'
PORT = 18090
# Container ForcAD cần cho vòng đời cờ: lưu trữ, ticker (nhịp tick), celery (chạy checker cắm/lấy cờ),
# http-receiver (nhận cờ các đội nộp). admin-api/nginx đã chạy sẵn khi bấm được nút trên web.
FLAG_SERVICES = ('postgres', 'redis', 'rabbitmq', 'celery', 'ticker', 'http-receiver')
SSH_EVERY = 60

lock = threading.Lock()
ssh_lock = threading.Lock()
state = {'job': None, 'ssh': {'ok': None, 'checked_at': None, 'message': 'Chưa kiểm tra'},
         'mirror': {'last_sync': None, 'copied': 0, 'errors': 0}}


def log(message):
    LOG_DIR.mkdir(exist_ok=True)
    with BRIDGE_LOG.open('a', encoding='utf-8') as fh:
        fh.write(f'{datetime.now():%Y-%m-%d %H:%M:%S} {message}\n')


def load_config():
    """Tải cấu hình theo hệ điều hành (xem cau_hinh.py)."""
    return cau_hinh.load()


def token():
    if not TOKEN_FILE.exists():
        if COMPOSE_MODE:
            raise RuntimeError('Thiếu tệp token của bridge.')
        TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
        try:
            fd = os.open(TOKEN_FILE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            pass
        else:
            with os.fdopen(fd, 'w', encoding='ascii') as fh:
                fh.write(secrets.token_hex(24))
    if not COMPOSE_MODE and os.name != 'nt':
        os.chmod(TOKEN_FILE, 0o600)
    value = TOKEN_FILE.read_text(encoding='ascii').strip()
    if not value:
        raise RuntimeError('Tệp token của bridge trống.')
    return value


run = procs.run


def listen_host():
    """Bind the host bridge where Docker can reach it without exposing it to the LAN."""
    if COMPOSE_MODE:
        return '0.0.0.0'
    override = os.environ.get('MEKO_BRIDGE_BIND', '').strip()
    if override:
        try:
            return str(ipaddress.ip_address(override))
        except ValueError as exc:
            raise RuntimeError('MEKO_BRIDGE_BIND must be an IP address.') from exc
    if sys.platform.startswith('linux'):
        try:
            result = run(['docker', 'network', 'inspect', 'bridge', '--format',
                          '{{(index .IPAM.Config 0).Gateway}}'], timeout=10)
            address = result.stdout.strip()
            if result.returncode == 0:
                return str(ipaddress.IPv4Address(address))
        except (OSError, subprocess.TimeoutExpired, ipaddress.AddressValueError):
            pass
        # Preserve CLI-only use when Docker is unavailable. In this mode the web
        # container cannot reach the host bridge until Docker is running.
        return '127.0.0.1'
    return '127.0.0.1'


def collector_pids():
    """Mọi tiến trình collect_checker.py đang chạy (kể cả bật bằng CLI), không chỉ do cầu nối bật."""
    return procs.find_pids('collect_checker.py')


def log_tail(path, lines=15):
    try:
        with path.open('rb') as file:
            end = file.seek(0, os.SEEK_END)
            file.seek(max(0, end - 32768))
            return file.read(32768).decode('utf-8', errors='replace').splitlines()[-lines:]
    except OSError:
        return []


def services():
    if COMPOSE_MODE:
        return None  # Compose trên máy quản lý vòng đời các service ForcAD.
    try:
        out = run(['docker', 'ps', '-a', '--filter', 'name=forcad-demo-', '--format', '{{.Names}}|{{.State}}'],
                  timeout=20).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    found = dict(line.split('|', 1) for line in out.splitlines() if '|' in line)
    return {name: found.get(f'forcad-demo-{name}-1', 'missing') for name in FLAG_SERVICES}


def ssh_config(cfg):
    path = Path(cfg['SSH_CONFIG'])
    if COMPOSE_MODE:
        with ssh_lock:
            return str(bridge_ssh.prepare_pool(path, Path('/run/meko/input-ssh-key'),
                                               Path('/run/meko/ssh'), LOG_DIR / 'pools',
                                               strict=os.environ.get('MEKO_BRIDGE_SSH_STRICT', '1') == '1'))
    if sys.platform.startswith('linux'):
        with ssh_lock:
            return str(bridge_ssh.prepare_host_pool(path, HERE / 'logs' / 'ssh',
                                                    HERE / 'logs' / 'pools', strict=True))
    return path.relative_to(ROOT).as_posix()


def check_ssh():
    try:
        cfg = load_config()
        if os.name == 'nt' and not COMPOSE_MODE:
            bridge_ssh.find_host_key(cfg['SSH_CONFIG'])
        config_path = ssh_config(cfg)
    except (cau_hinh.ConfigError, OSError, ValueError) as exc:
        state['ssh'] = {'ok': False, 'checked_at': time.time(), 'message': f'Cấu hình lỗi: {exc}'[:200]}
        return False
    try:
        proc = run(['ssh', '-F', config_path,
                    '-o', 'ConnectTimeout=15', '-o', 'BatchMode=yes',
                    'checker', 'echo SSH_OK'], timeout=40, cwd=str(ROOT))
        ok = proc.returncode == 0 and 'SSH_OK' in proc.stdout
        message = 'SSH tới máy chấm OK' if ok else (proc.stderr.strip().splitlines() or ['SSH lỗi'])[-1]
    except (OSError, subprocess.TimeoutExpired) as exc:
        ok, message = False, f'SSH lỗi: {type(exc).__name__}'
    state['ssh'] = {'ok': ok, 'checked_at': time.time(), 'message': message[:200]}
    return ok


def ssh_loop():
    while True:
        try:
            check_ssh()
        except Exception as exc:  # không để luồng nền chết
            log(f'ssh check failed: {exc!r}')
        time.sleep(SSH_EVERY)


def start_collector():
    if collector_pids():
        return 'Collector đã chạy sẵn.'
    cfg = load_config()
    config_path = ssh_config(cfg)
    env = {**os.environ, 'MEKO_SSH_CONFIG': config_path, 'MEKO_LAB': cfg['MAIN_LAB'], 'PYTHONUNBUFFERED': '1'}
    LOG_DIR.mkdir(exist_ok=True)
    with COLLECTOR_LOG.open('a', encoding='utf-8') as fh:
        fh.write(f'\n===== {datetime.now():%Y-%m-%d %H:%M:%S} bật collector: {cfg["COLLECTOR_LABS"]} =====\n')
        fh.flush()
        procs.spawn_background([procs.python_exe(), str(FORCAD / 'collect_checker.py'),
                                '--rpc-only', '--labs', cfg['COLLECTOR_LABS']], ROOT, env, fh)
    time.sleep(4)
    if not collector_pids():
        raise RuntimeError('Collector tắt ngay sau khi bật. Xem log: ' + ' | '.join(log_tail(COLLECTOR_LOG, 3)))
    return 'Đã bật collector.'


def stop_collector():
    pids = collector_pids()
    if not pids:
        return 'Collector không chạy.'
    procs.kill_pids(pids)
    time.sleep(1)
    if collector_pids():
        raise RuntimeError('Không dừng được collector.')
    with COLLECTOR_LOG.open('a', encoding='utf-8') as fh:
        fh.write(f'===== {datetime.now():%Y-%m-%d %H:%M:%S} đã dừng collector =====\n')
    return f'Đã dừng collector ({len(pids)} tiến trình).'


def start_flag_system():
    if COMPOSE_MODE:
        if not check_ssh():
            raise RuntimeError(state['ssh']['message'])
        return start_collector()
    steps = []
    proc = run(['docker', 'compose', '-f', str(FORCAD / 'docker-compose.yml'), 'up', '-d', *FLAG_SERVICES],
               timeout=300, cwd=str(FORCAD))
    if proc.returncode != 0:
        raise RuntimeError('docker compose lỗi: ' + (proc.stderr.strip().splitlines() or ['?'])[-1])
    bad = {k: v for k, v in (services() or {}).items() if v != 'running'}
    if bad:
        raise RuntimeError('Container chưa chạy: ' + ', '.join(f'{k}={v}' for k, v in bad.items()))
    steps.append('Dịch vụ cờ đã chạy.')
    if not check_ssh():
        steps.append('CẢNH BÁO: ' + state['ssh']['message'] + ' — collector vẫn bật nhưng sẽ không cắm được cờ.')
    steps.append(start_collector())
    return ' '.join(steps)


def start_gateway():
    import meko
    if os.name == 'nt' and not check_ssh():
        raise RuntimeError(state['ssh']['message'])
    return meko.gateway_start(load_config())


def stop_gateway():
    import meko
    return meko.gateway_stop(load_config())


def gateway_info():
    """Trạng thái gateway cho /status: đang chạy + bảng cổng (local -> đội/dịch vụ)."""
    if COMPOSE_MODE:
        return {'running': False, 'pid': None, 'ports': []}
    import meko
    try:
        cfg = load_config()
        pid = meko._gateway_pid()
        plan = meko.cau_hinh.gateway_plan(cfg)
        _, host = meko.gateway_bind_display(cfg)
        ports = [{'url': f'{host}:{row["local"]}', 'target': f'{row["team"]} {row["lab"]}:{row["port"]}'} for row in plan]
        return {'running': bool(pid), 'pid': pid, 'host': host, 'ports': ports}
    except Exception as exc:
        return {'running': False, 'pid': None, 'ports': [], 'error': str(exc)}


ACTIONS = {'flag-system/start': ('Bật bộ cờ', start_flag_system),
           'collector/start': ('Bật collector', start_collector),
           'collector/stop': ('Dừng collector', stop_collector),
           'gateway/start': ('Bật gateway', start_gateway),
           'gateway/stop': ('Dừng gateway', stop_gateway)}

RECOVERY_GROUPS = frozenset(('web', 'curveball', 'padding_oracle', 'rsa_broadcast', 'pwnrev'))
RECOVERY_AGENT = '/usr/local/lib/meko-recovery/agent.py'
MIRROR_AGENT = '/usr/local/lib/meko-recovery/mirror.py'


def recovery_args(path, method):
    parts = path.strip('/').split('/')
    if len(parts) < 3 or parts[0] != 'recovery':
        return None
    team, group = parts[1:3]
    if not re.fullmatch(r'team(?:10|[1-9])', team) or group not in RECOVERY_GROUPS:
        return None
    if method == 'GET' and len(parts) == 3:
        return team, group, 'list', None
    if method == 'POST' and len(parts) == 4 and parts[3] == 'snapshot':
        return team, group, 'snapshot', None
    if (method == 'POST' and len(parts) == 5 and parts[3] == 'restore'
            and re.fullmatch(r'[0-9a-f]{64}', parts[4])):
        return team, group, 'restore', parts[4]
    return None


def recovery_call(team, group, action, version=None):
    cfg = load_config()
    args = ['ssh', '-F', ssh_config(cfg), '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10',
            team, 'sudo', '-n', 'python3', RECOVERY_AGENT, action, group]
    if version:
        args.append(version)
    try:
        proc = run(args, timeout=330 if action == 'restore' else 45, cwd=str(ROOT))
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError('VM đội không phản hồi trong thời gian cho phép.') from exc
    if proc.returncode:
        raise RuntimeError((proc.stderr.strip().splitlines() or ['Recovery agent failed.'])[-1][:300])
    try:
        return json.loads(proc.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError) as exc:
        raise RuntimeError('Recovery agent returned invalid JSON.') from exc


def _binary_ssh(host, program, arguments, payload=None):
    cfg = load_config()
    command = ['ssh', '-F', ssh_config(cfg), '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10',
               host, 'sudo', '-n', 'python3', program, *arguments]
    try:
        proc = subprocess.run(command, input=payload, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, timeout=120, cwd=str(ROOT))
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f'{host}: archive transfer timed out.') from exc
    if proc.returncode:
        raise RuntimeError((proc.stderr.decode('utf-8', 'replace').strip().splitlines()
                            or [f'{host}: archive transfer failed.'])[-1][:300])
    return proc.stdout


def mirror_list(team):
    data = _binary_ssh('checker', MIRROR_AGENT, ['list', team])
    return json.loads(data.decode('utf-8').strip().splitlines()[-1])['groups']


def mirror_copy(team, group, version):
    data = _binary_ssh(team, RECOVERY_AGENT, ['export', group, version])
    _binary_ssh('checker', MIRROR_AGENT, ['put', team, group, version], data)


def mirror_loop():
    while True:
        if not state['ssh'].get('ok'):
            time.sleep(60)
            continue
        copied, errors = 0, 0
        for number in range(1, 11):
            team = f'team{number}'
            try:
                mirrored = mirror_list(team)
                for group in RECOVERY_GROUPS:
                    versions = recovery_call(team, group, 'list')['versions']
                    existing = set(mirrored.get(group, []))
                    for row in versions:
                        version = row['id']
                        if version not in existing:
                            mirror_copy(team, group, version)
                            copied += 1
            except Exception:
                errors += 1
        state['mirror'] = {'last_sync': time.time(), 'copied': copied, 'errors': errors}
        if copied or errors:
            log(f'recovery mirror: copied={copied}, failed_teams={errors}')
        time.sleep(300)


def recovery_job(team, group, action, version):
    if action == 'restore':
        try:
            mirrored = mirror_list(team)
            if version in mirrored.get(group, []):
                data = _binary_ssh('checker', MIRROR_AGENT, ['get', team, group, version])
                _binary_ssh(team, RECOVERY_AGENT, ['import', group, version], data)
        except Exception:
            pass  # The local, root-owned copy can still be restored without the mirror.
    result = recovery_call(team, group, action, version)
    return (f'{team}/{group}: đã lưu phiên bản {result["id"][:12]}' if action == 'snapshot'
            else f'{team}/{group}: đã khôi phục {result["restored"][:12]}')


def run_job(name, label, func):
    try:
        message, ok = func(), True
    except Exception as exc:
        message, ok = str(exc) or type(exc).__name__, False
    log(f'{name}: {"OK" if ok else "LỖI"} {message}')
    with lock:
        state['job'].update(state='done' if ok else 'failed', message=message, finished_at=time.time())


def status():
    try:
        cfg, config_error = load_config(), None
    except (cau_hinh.ConfigError, OSError, ValueError) as exc:
        cfg, config_error = {}, str(exc)
    pids = collector_pids()
    return {'bridge': 'ok', 'labs': cfg.get('COLLECTOR_LABS'), 'pool': cfg.get('POOL'), 'config_error': config_error,
            'services': services(), 'services_managed': 'docker-compose' if COMPOSE_MODE else None,
            'collector': {'running': bool(pids), 'pids': pids, 'log': log_tail(COLLECTOR_LOG)},
            'gateway': gateway_info(), 'ssh': state['ssh'], 'mirror': state['mirror'], 'job': state['job']}


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, data):
        body = json.dumps(data, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def authorized(self):
        if hmac.compare_digest(self.headers.get('X-Bridge-Token', '').encode('utf-8'), token().encode('ascii')):
            return True
        self.reply(403, {'error': 'Sai mã cầu nối.'})
        return False

    def do_GET(self):
        if not self.authorized():
            return
        recovery = recovery_args(self.path, 'GET')
        if recovery:
            try:
                team, group, _, _ = recovery
                local = recovery_call(*recovery)
                try:
                    mirrored = mirror_list(team)
                    known = {item['id'] for item in local['versions']}
                    local['versions'].extend({'id': version, 'at': None, 'files': 0, 'bytes': 0,
                                              'mirrored': True} for version in mirrored.get(group, [])
                                             if version not in known)
                except Exception:
                    pass
                return self.reply(200, local)
            except Exception as exc:
                return self.reply(503, {'error': str(exc)[:300]})
        if self.path == '/gateway/status' and not COMPOSE_MODE:
            with lock:
                job = state['job']
                gateway_job = dict(job) if job and job['name'].startswith('gateway/') else None
            return self.reply(200, {**gateway_info(), 'job': gateway_job})
        if self.path != '/status':
            return self.reply(404, {'error': 'Không có'})
        self.reply(200, status())

    def do_POST(self):
        if not self.authorized():
            return
        recovery = recovery_args(self.path, 'POST')
        if recovery:
            team, group, action, version = recovery
            name = f'recovery/{team}/{group}/{action}'
            label = f'{"Lưu phiên bản" if action == "snapshot" else "Khôi phục"} {team}/{group}'
            with lock:
                job = state['job']
                if job and job['state'] == 'running':
                    return self.reply(409, {'error': f'Đang chạy: {job["label"]}. Chờ xong rồi thử lại.'})
                state['job'] = {'name': name, 'label': label, 'state': 'running', 'message': '',
                                'started_at': time.time(), 'finished_at': None}
            threading.Thread(target=run_job, args=(name, label,
                             lambda: recovery_job(team, group, action, version)), daemon=True).start()
            return self.reply(202, {'status': 'started', 'label': label})
        name = self.path.strip('/')
        if COMPOSE_MODE and name.startswith('gateway/'):
            return self.reply(409, {'error': 'Gateway chạy trên máy chủ. Dùng python meko.py gateway start hoặc stop.'})
        if name not in ACTIONS:
            return self.reply(404, {'error': 'Không có thao tác này'})
        label, func = ACTIONS[name]
        with lock:
            job = state['job']
            if job and job['state'] == 'running':
                return self.reply(409, {'error': f'Đang chạy: {job["label"]}. Chờ xong rồi bấm lại.'})
            state['job'] = {'name': name, 'label': label, 'state': 'running', 'message': '',
                            'started_at': time.time(), 'finished_at': None}
        threading.Thread(target=run_job, args=(name, label, func), daemon=True).start()
        self.reply(202, {'status': 'started', 'label': label})

    def log_message(self, *args):
        pass


def main():
    token()
    host = listen_host()
    try:
        server = ThreadingHTTPServer((host, PORT), Handler)
    except OSError:
        log('cổng 18090 đã dùng — cầu nối đã chạy sẵn, thoát.')
        return
    threading.Thread(target=ssh_loop, daemon=True).start()
    if COMPOSE_MODE:
        threading.Thread(target=mirror_loop, daemon=True).start()
    log(f'cầu nối chạy ở {host}:{PORT}')
    server.serve_forever()


if __name__ == '__main__':
    main()
