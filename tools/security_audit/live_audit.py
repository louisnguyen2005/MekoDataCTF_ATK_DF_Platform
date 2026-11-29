"""Live, bounded pool146 checks: command -> streaming output -> separate TXT evidence."""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import threading
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
HOSTS = {'team1': '10.90.0.11', 'team2': '10.90.0.12', 'team3': '10.90.0.13'}

def redact(text):
    text = re.sub(r'(?i)\b(?:FLAG|CTF)\{[^}]*\}', '[REDACTED_FLAG]', text)
    text = re.sub(r'\b[A-Z0-9]{31}=', '[REDACTED_FLAG]', text)
    return re.sub(r'(?i)((?:x-team-token|authorization|set-cookie)\s*[:=]\s*)[^\r\n]+', r'\1[REDACTED]', text)

class Runner:
    def __init__(self, args):
        self.args = args
        self.folder = args.output / dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        self.folder.mkdir(parents=True, exist_ok=False)
        self.results = []
        self.index = 0

    def run(self, group, label, command, host=None, timeout=45, assess=None):
        self.index += 1
        folder = self.folder / group
        folder.mkdir(exist_ok=True)
        path = folder / f'{self.index:03d}_{label}.txt'
        if host:
            remote = 'sh -lc ' + shlex.quote(command)
            # Windows OpenSSH ProxyJump reparses -F; avoid an absolute path with spaces.
            config = os.path.relpath(self.args.ssh_config, ROOT)
            argv = ['ssh', '-F', config, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=12', host, remote]
        else:
            argv = command
        output = []
        started = dt.datetime.now(dt.timezone.utc).isoformat()
        timed_out = threading.Event()
        with path.open('w', encoding='utf-8-sig', buffering=1) as log:
            def emit(line):
                safe = redact(line)
                print(safe, flush=True)
                log.write(safe + '\n')
            emit(f'UTC: {started}\nNHOM: {group}\nNGUON: {host or "Windows local"}')
            emit('LENH DANG CHAY: ' + subprocess.list2cmdline(argv))
            if host:
                emit('LENH TREN VM: ' + command)
            emit('--- LOG BAT DAU ---')
            try:
                proc = subprocess.Popen(argv, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                        text=True, encoding='utf-8', errors='replace', bufsize=1)
                def stop():
                    timed_out.set()
                    if os.name == 'nt':
                        subprocess.run(['taskkill', '/PID', str(proc.pid), '/T', '/F'], capture_output=True)
                    else:
                        proc.kill()
                timer = threading.Timer(timeout, stop)
                timer.start()
                try:
                    for line in proc.stdout:
                        line = line.rstrip('\r\n')
                        output.append(line)
                        emit(line)
                    code = proc.wait()
                finally:
                    timer.cancel()
                    proc.stdout.close()
            except OSError as exc:
                code = -1
                output.append(str(exc))
                emit(str(exc))
            text = '\n'.join(output)
            status, risk, fix = assess(code, text) if assess else (
                'OBSERVED' if code == 0 else 'NOT_VERIFIED',
                'Du lieu quan sat; khong tu suy ra he thong da bi tan cong.',
                'Doi chieu log va chinh sach theo host/nguon do.')
            if host and code == 255:
                status, risk, fix = 'NOT_VERIFIED', 'SSH khong ket noi duoc; phep thu chua chay tren VM.', 'Kiem tra config ProxyJump, khoa SSH, VPN va duong dan -F.'
            if timed_out.is_set():
                status, risk = 'TIMEOUT', 'Lenh vuot thoi gian; khong ket luan da chan tan cong.'
            emit(f'--- LOG KET THUC ---\nEXIT_CODE: {code}\nTRANG_THAI: {status}\nRUI_RO: {risk}\nHUONG_KHAC_PHUC: {fix}')
            self.results.append(dict(group=group, label=label, utc=started, host=host, command=argv,
                                     remote_command=command if host else None, exit_code=code,
                                     status=status, risk=risk, remediation=fix,
                                     log=path.relative_to(self.folder).as_posix()))
        return code, text

    def remote_python(self, group, label, host, code, assess=None, timeout=45):
        return self.run(group, label, 'python3 -u -c ' + shlex.quote(code), host, timeout, assess)

    def save(self):
        (self.folder/'results.json').write_text(json.dumps(self.results, ensure_ascii=False, indent=2), encoding='utf-8')
        lines = ['KET LUAN SAU KHI CHAY LENH', 'Phan biet phep thu chu dong voi bang chung tan cong thanh cong.',
                 'Khong ket luan an toan toan dien tu ping, Nmap, scanner hay kiem tra gioi han RAM.', '']
        for r in self.results:
            lines.extend([f"[{r['group']}] {r['label']}: {r['status']}", 'Rui ro: '+r['risk'],
                          'Khac phuc: '+r['remediation'], 'Log: '+r['log'], ''])
        (self.folder/'DANH_GIA_RUI_RO.txt').write_text('\n'.join(lines), encoding='utf-8-sig')
        manifest=[]
        for p in sorted(self.folder.rglob('*')):
            if p.is_file() and p.name!='SHA256SUMS.txt':
                manifest.append(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.relative_to(self.folder).as_posix())
        (self.folder/'SHA256SUMS.txt').write_text('\n'.join(manifest)+'\n',encoding='utf-8')
        print('\nDA LUU LOG: '+str(self.folder), flush=True)

def nmap_assess(code, text):
    if code != 0:
        return 'NOT_VERIFIED', 'Nmap chua chay thanh cong.', 'Cai nmap tren VM nguon va kiem tra SSH.'
    opened = re.findall(r'(?m)^(\d+)/tcp\s+open\b', text)
    unwanted = sorted(set(opened)-{'22','80','9011','9012','9013'})
    return ('REVIEW' if unwanted else 'OBSERVED',
            'Cong TCP mo: '+(','.join(opened) or 'khong thay')+'. Nmap thay cong khong dong nghia xam nhap thanh cong.',
            'Ra soat cong ngoai du kien '+','.join(unwanted)+'. Chi cho phep nguon/cac cong can thiet; doi chieu OpenStack Security Group va firewall guest.')

def malware_assess(code, text):
    if 'SCANNER_MISSING' in text or 'DATABASE_UNAVAILABLE' in text:
        return 'NOT_VERIFIED','Chua co scanner/du lieu chu ky hop le.','Cai ClamAV va cap nhat database; khong tat antivirus.'
    if 'INFECTED_FILE' in text:
        return 'ALERT','Scanner bao tep nghi ma doc trong thu muc ung dung. Chua xac nhan da thuc thi.','Luu hash, cach ly tep theo quy trinh, doi chieu false positive va dieu tra truoc khi xoa.'
    if 'EICAR_DETECTED' in text and 'APPLICATION_SCAN_CLEAN' in text:
        return 'OBSERVED','Scanner nhan EICAR; mau quet ung dung khong bao nhiem. Khong chung minh upload/EDR chan thuc thi.','Tich hop scanner vao upload, fail closed khi scanner hong; kiem tra them log pipeline.'
    return 'NOT_VERIFIED','Scanner/test khong tra ket qua day du.','Doc exit code va log database; chay lai sau khi chuan bi scanner.'

def auth_assess(code, text):
    failed = sum('Failed password' in line or 'Invalid user' in line for line in text.splitlines())
    missing = 'fail2ban-client: command not found' in text
    return ('REVIEW' if missing or failed else 'OBSERVED',
            f'Mau log co {failed} dong dang nhap that bai. '+('Khong co fail2ban-client. ' if missing else '')+'Khong suy ra xam nhap thanh cong.',
            'Doi chieu IP/UTC/Accepted log; kiem tra va cai dat fail2ban theo chinh sach; doi chieu ruleset guest va Security Group.')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--groups',default='network,nmap,resources,http,malware,auth')
    p.add_argument('--hosts',default='team1,team2,team3')
    p.add_argument('--scan-from',choices=['checker','team1'],default='checker')
    p.add_argument('--ssh-config',type=Path,default=ROOT/'windows/ops/pool146/management-config')
    p.add_argument('--output',type=Path,default=ROOT/'artifacts/security-live')
    p.add_argument('--memory-probe',action='store_true',help='Disposable cgroup: 64 MiB/8 tasks/20s; never target application processes')
    a=p.parse_args();groups=a.groups.split(',');hosts=a.hosts.split(',')
    if not set(groups)<={'network','nmap','resources','http','malware','auth'} or not set(hosts)<=set(HOSTS):p.error('Nhom/host khong hop le')
    r=Runner(a)
    try:
        for host in hosts:
            ip=HOSTS[host]
            if 'network' in groups:
                r.run('01_PING_MANG',host+'_ping',f'hostname; ip route get {ip}; ping -n -c 4 -W 2 -i 0.5 {ip}',a.scan_from,
                      assess=lambda c,t:('OBSERVED','Ping co phan hoi.' if c==0 else 'Ping khong phan hoi; khong chung minh host down/chan scan.', 'Doi chieu ICMP policy, Nmap TCP va log firewall.'))
            if 'nmap' in groups:
                r.run('02_NMAP_SCAN',host+'_tcp',f'nmap -sT -Pn -n -v --reason --max-retries 1 --max-rate 10 --host-timeout 45s -p 22,80,443,9011,9012,9013,3306,5432,3000,18080 {ip}',a.scan_from,65,nmap_assess)
            if 'resources' in groups:
                r.run('03_BO_NHO_TAI_NGUYEN',host+'_limits','free -m; systemctl show apache2 meko-boutique meko-crypto@curveball meko-crypto@padding_oracle meko-crypto@ecdsa_nonce -p Id -p ActiveState -p MemoryMax -p TasksMax -p CPUQuotaPerSecUSec; sysctl kernel.randomize_va_space; sudo -n journalctl -k --since "15 minutes ago" -n 40 --no-pager | grep -Ei "oom|out of memory|segfault|killed process" || true',host)
                if a.memory_probe:
                    unit='meko-audit-'+uuid.uuid4().hex[:10]
                    alloc='import time; x=bytearray(96*1024*1024); print("ALLOCATED_96M",flush=True); time.sleep(2)'
                    cmd=f'sudo -n systemd-run --unit={unit} --wait --pipe -p MemoryMax=64M -p MemorySwapMax=0 -p TasksMax=8 -p CPUQuota=25% -p RuntimeMaxSec=20 /usr/bin/python3 -u -c '+shlex.quote(alloc)
                    r.run('03_BO_NHO_TAI_NGUYEN',host+'_bounded_memory',cmd,host,35,
                          lambda c,t: ('OBSERVED' if 'oom-kill' in t else 'REVIEW',
                                       'Cgroup thu 64 MiB da OOM-kill.' if 'oom-kill' in t else 'Can doi chieu log cgroup.',
                                       'Exit 1 cua systemd-run la ket qua du kien neu OOM-kill; xem memory_evidence va health_after.'))
                    def budget(c,t):
                        ok='Result=oom-kill' in t or 'MemoryError' in t
                        return ('OBSERVED' if ok else 'REVIEW','Cgroup thu nghiem bi gioi han RAM.' if ok else 'Chua thay bang chung OOM kill trong cgroup thu.', 'Khong suy ra dich vu ung dung co cung bao ve; doi chieu MemoryMax cua tung service. Khong day la phep thu buffer overflow.')
                    r.run('03_BO_NHO_TAI_NGUYEN',host+'_memory_evidence',f'sudo -n systemctl show {unit}.service -p Result -p ExecMainCode -p ExecMainStatus -p MemoryMax; sudo -n journalctl -u {unit}.service -n 25 --no-pager',host,30,budget)
                    r.run('03_BO_NHO_TAI_NGUYEN',host+'_memory_cleanup',f'sudo -n systemctl reset-failed {unit}.service',host)
                r.run('03_BO_NHO_TAI_NGUYEN',host+'_health_after',f'curl --max-time 8 -s -o /dev/null -w "HTTP %{{http_code}}\\n" http://{ip}/',a.scan_from)
            if 'malware' in groups:
                code='''import shutil,subprocess,tempfile,pathlib
if not shutil.which('clamscan'): print('SCANNER_MISSING',flush=True);raise SystemExit(2)
subprocess.run(['clamscan','--version'])
with tempfile.TemporaryDirectory(prefix='meko-audit-eicar-') as d:
 f=pathlib.Path(d)/'eicar-test.txt'
 f.write_bytes(b'X5O!P%@AP[4'+bytes([92])+b'PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*')
 q=subprocess.run(['clamscan','--no-summary',str(f)])
 print('EICAR_DETECTED' if q.returncode==1 else 'DATABASE_UNAVAILABLE',flush=True)
paths=[str(p) for p in [pathlib.Path('/opt/meko-boutique'),pathlib.Path('/usr/local/lib/meko-crypto')] if p.exists()]
if paths:
 q=subprocess.run(['sudo','-n','clamscan','-r','--infected','--max-files=1000','--max-filesize=10M','--max-scansize=100M']+paths)
 print('APPLICATION_SCAN_CLEAN' if q.returncode==0 else 'INFECTED_FILE' if q.returncode==1 else 'DATABASE_UNAVAILABLE',flush=True)
'''
                r.remote_python('04_MALWARE',host+'_scanner',host,code,malware_assess,180)
            if 'auth' in groups:
                r.run('05_SSH_FIREWALL',host+'_controls','sudo -n nft list ruleset; sudo -n fail2ban-client status sshd; sudo -n journalctl -u ssh -u sshd --since "15 minutes ago" -n 120 --no-pager -o short-iso',host,assess=auth_assess)
        if 'http' in groups:
            trace="""import sys
sys.path.insert(0,sys.argv.pop(1))
import audit
original=audit.Audit.request
def request(opener,url,method='GET',body=None,headers=None):
 print('HTTP DANG CHAY: '+method+' '+url,flush=True)
 result=original(opener,url,method,body,headers)
 print('HTTP KET QUA: '+str(result[0])+' '+method+' '+url,flush=True)
 return result
audit.Audit.request=staticmethod(request)
raise SystemExit(audit.main())
"""
            r.run('06_HTTP_WEB','bounded_http',[sys.executable,'-u','-c',trace,str(ROOT/'tools/security_audit'),'--output',str(r.folder/'06_HTTP_WEB/details'),'--website','http://127.0.0.1:3000','--forcad','http://127.0.0.1:18080','--http-probes','--bruteforce'],timeout=100)
            for report in (r.folder/'06_HTTP_WEB/details').glob('*/results.json'):
                d=json.loads(report.read_text())
                for item in d['results']:
                    if item['scope']=='live':
                        f=r.folder/'06_HTTP_WEB'/('ket_qua_'+item['name']+'.txt')
                        f.write_text(json.dumps(item,ensure_ascii=False,indent=2),encoding='utf-8-sig')
                        r.results.append(dict(group='06_HTTP_WEB',label=item['name'],status=item['status'],risk=item.get('detail',''),remediation='Doi chieu HTTP status va log reverse proxy; neu FAIL ra soat CSRF, token, body/rate limits.',log=f.relative_to(r.folder).as_posix()))
    except KeyboardInterrupt:
        print('Nguoi dung dung; van luu log da co.',flush=True)
    finally:
        r.save()

if __name__=='__main__':
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8',errors='replace')
    main()
