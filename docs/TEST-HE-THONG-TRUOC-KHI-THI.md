# Kiểm thử hệ thống trước khi thi — từng lệnh PowerShell

Áp dụng cho **Full Rounds: 2 round, 3 đội, pool141**, Windows và Docker Desktop.
Đối chiếu mã nguồn ngày 17/11/2026. Đây là hướng dẫn để thực hiện; việc tạo tài liệu
không có nghĩa các bước diễn tập dưới đây đã được chạy thành công.

## Cách dùng

- **Phần A, bước 1–9:** kiểm tra và chuẩn bị; không mở round, không tạo điểm.
  Một số lệnh bật dịch vụ, sửa bridge hoặc đồng bộ token có ghi rõ.
- **Phần B, bước 10–17:** diễn tập thật, tạo cờ/điểm và lưu hồ sơ. Chỉ làm trên
  **lượt diễn tập đã được BTC đồng ý**, trước cuộc thi; không làm giữa lượt thi chính thức.
- **Phần C:** trả hệ thống về trạng thái sẵn sàng và kiểm tra ngay trước giờ thi.
- Thực hiện lần lượt; bước không đạt thì xử lý trước khi đi tiếp. Không chép toàn bộ
  tài liệu vào terminal để chạy một lần.
- Các lệnh mặc định chạy trên **máy BTC**, PowerShell thường. Chỉ dùng Administrator
  ở đoạn có ghi rõ. Không cần đăng nhập shell vào container trước.
- Dùng **Terminal A** cho kiểm tra, **Terminal B** giữ website, **Terminal C** giữ bridge.
  Các biến/hàm ở bước 1 và 10 được giữ trong Terminal A; đóng terminal thì phải nạp lại.
- Không dùng `docker compose down -v`, Docker factory reset, `full_reset.py`, `control.py setup`
  hoặc file `KHOI-DONG-LAI-MEKO.bat` cũ để kiểm thử cấu hình này.
- Không bật transcript/screen recording khi nhập mật khẩu, đọc flag hoặc backup chứa bí mật.

## Sơ đồ cần kiểm chứng

```text
Tài khoản đội → website :3000 → receiver ForcAD :18080 → điểm/bảng xếp hạng
                                    ↑
Docker ticker/worker → file RPC → collector Windows → SSH pool141 → agent checker
                                                                   ↓
                                 team1 .11 / team2 .12 / team3 .13
                                 Web :80, Crypto :9011/:9012/:9013
```

# Phần A — kiểm tra và chuẩn bị

## 1. Đặt đường dẫn và kiểm tra công cụ — Terminal A

```powershell
$Root = 'C:\Users\Admin\Desktop\MekoDataCTF_dat\MekoDataCTF_dat'
Set-Location -LiteralPath $Root
$Py = 'C:\Users\Admin\python.exe'
$Compose = Join-Path $Root 'platform\ForcAD-demo\docker-compose.yml'
$Forcad = 'http://127.0.0.1:18080'
$Website = 'http://127.0.0.1:3000'
$Stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$Run = Join-Path $Root "artifacts\preflight-$Stamp"
New-Item -ItemType Directory -Path $Run -ErrorAction Stop | Out-Null
$env:PYTHONUTF8 = '1'

function dc { & docker compose -f $Compose @args }

Test-Path -LiteralPath $Py
Test-Path -LiteralPath $Compose
& $Py -X utf8 --version
node --version
npm --version
docker --version
docker compose version
git status --short --branch
```

**Đạt:** hai Test-Path trả True; Python, Node, npm và Compose chạy được.
Nếu chuyển máy, sửa `$Root`, `$Py`; các đường dẫn còn lại tính từ `$Root`.
`git status` có thay đổi thì ghi nhận phiên bản đang dùng, không tự reset/xóa.

```powershell
git rev-parse HEAD | Set-Content -Encoding utf8 (Join-Path $Run 'source-commit.txt')
& $Py -X utf8 .\khoi-dong\meko.py config
```

**Đạt:** LABS=`full_rounds,full_rounds/round2`, POOL=`pool141`,
CHECKER_DIRS=`full_rounds full_rounds_crypto`.
Nếu sai: sửa file cấu hình theo hệ điều hành (`khoi-dong/cau-hinh.conf` trên Linux, `windows/cau-hinh.windows.conf` trên Windows), rồi chạy lại; không đổi pool theo phỏng đoán.

## 2. Kiểm tra Docker

```powershell
docker context show
docker version
```

**Đạt:** có cả Client và Server. Nếu chưa bật Docker:

```powershell
Start-Process -FilePath 'C:\Program Files\Docker\Docker\Docker Desktop.exe' -WindowStyle Hidden
```

Đợi Docker báo engine chạy, rồi chạy lại `docker version`.

### Chỉ khi gặp lại lỗi gắn VHDX / E_ACCESSDENIED

Kiểm tra log trước:

```powershell
Get-Content "$env:LOCALAPPDATA\Docker\log\host\com.docker.backend.exe.log" -Tail 80
Test-Path -LiteralPath 'D:\DockerData\DockerDesktopWSL\disk\docker_data.vhdx'
```

Nếu đúng lỗi gắn **ổ trên**, mở **PowerShell Run as administrator** và chạy:

```powershell
docker desktop stop --timeout 30
powershell -NoProfile -ExecutionPolicy Bypass -File 'C:\Users\Admin\Desktop\MekoDataCTF_dat\MekoDataCTF_dat\artifacts\docker-recovery\mount-docker-disk.ps1'
docker desktop start --timeout 60
docker version
```

**Đạt:** lệnh mount thành công, Docker có Server. Script dùng đúng ổ D đã chẩn đoán;
không áp dụng cho đường dẫn khác nếu chưa kiểm tra. Nếu còn lỗi, dừng ở đây và đọc
[hướng dẫn khôi phục](../artifacts/docker-recovery/README.md), không factory reset.

## 3. Bật ForcAD, chờ database và initializer

Quay lại Terminal A:

```powershell
dc up -d
if ($LASTEXITCODE -ne 0) { throw 'Compose không bật được; xem lỗi phía trên.' }
dc ps -a
dc exec -T postgres pg_isready -U forcad
```

Nếu database chưa sẵn sàng, chờ có giới hạn:

```powershell
$DbReady = $false
for ($Attempt = 1; $Attempt -le 30; $Attempt++) {
    dc exec -T postgres pg_isready -U forcad
    if ($LASTEXITCODE -eq 0) { $DbReady = $true; break }
    Start-Sleep -Seconds 2
}
if (-not $DbReady) { throw 'Database chưa sẵn sàng. Chạy: dc logs --tail 60 postgres' }
dc logs --tail 15 initializer
```

**Đạt:** postgres accepting connections; initializer hoàn tất `Successfully initialized`
hoặc `Already initialized`, container initializer Exited (0). Nếu initializer còn chạy,
chờ hoàn tất; không chạy reset để chữa lỗi chờ.

```powershell
dc exec -T ticker python /app/scripts/setup_round1.py
if ($LASTEXITCODE -ne 0) { throw 'Schema chưa cập nhật thành công.' }
dc ps -a
(Invoke-WebRequest -UseBasicParsing "$Forcad/" -TimeoutSec 15).StatusCode
(Invoke-WebRequest -UseBasicParsing "$Forcad/admin/" -TimeoutSec 15).StatusCode
```

**Đạt:** schema hoàn tất, 11 dịch vụ Up và initializer Exited (0), hai HTTP 200.
Nếu API 502 dù trang chính 200:

```powershell
dc logs --tail 40 postgres rabbitmq initializer client-api admin-api http-receiver nginx
```

Không chia sẻ log nguyên bản: một số log initializer/receiver có token/flag.

## 4. Kiểm tra roster, task, trạng thái hai vòng

```powershell
dc exec -T postgres psql -X -v ON_ERROR_STOP=1 -U forcad -d forcad -c 'SELECT id,name,ip,active FROM Teams ORDER BY id;'
dc exec -T postgres psql -X -v ON_ERROR_STOP=1 -U forcad -d forcad -c 'SELECT id,name,checker,active FROM Tasks ORDER BY id;'
dc exec -T postgres psql -X -v ON_ERROR_STOP=1 -U forcad -d forcad -c 'SELECT enabled,resetting FROM MekodataRoundControl;'
dc exec -T postgres psql -X -v ON_ERROR_STOP=1 -U forcad -d forcad -c 'SELECT configured,phase,lab,slot,tick,inactive_slots,timing FROM MekodataRound1;'
```

**Đạt trước thi:**

- team1=`10.90.0.11`, team2=`10.90.0.12`, team3=`10.90.0.13`, active=true.
- Có 5 checker trong `/checkers/full_rounds/` và 3 trong `/checkers/full_rounds_crypto/`.
- Hai slot có lab `full_rounds` và `full_rounds_crypto`.
- running/enabled=false, resetting=false; vòng đầu ready, tick=0; vòng hai ready.
- Chọn Web thì 5 task Web active, task Crypto inactive là đúng.

Nếu chưa có hai slot, chỉ cấu hình bằng bước 10–11 trên **lượt diễn tập** hoặc lượt mới
chưa có điểm. Không UPDATE trực tiếp bảng lifecycle để ép trạng thái.

## 5. Kiểm tra SSH và dịch vụ VM

### 5.1. Xem đích SSH, không đọc private key

```powershell
ssh -G -F .\ops\pool141\management-config checker | Select-String '^(hostname|user|port|proxyjump|proxycommand|identityfile) '
ssh -F .\ops\pool141\management-config -o BatchMode=yes -o ConnectTimeout=15 checker 'echo SSH_OK; hostname; date -Is'
```

**Đạt:** không hỏi password, có SSH_OK và hostname checker.
Nếu timeout: bật sandbox đúng pool, kết nối VPN/mạng quản trị và kiểm tra hop trong config.
Không thay địa chỉ SSH ngẫu nhiên. Khi lần đầu có thông báo host key, xác minh fingerprint
với hạ tầng và chấp nhận thủ công; không tắt StrictHostKeyChecking.

### 5.2. Kiểm agent và cổng từ chính checker

```powershell
ssh -F .\ops\pool141\management-config -o BatchMode=yes -o ConnectTimeout=15 checker 'sudo -n test -r /opt/meko-checker/agent.py && echo WEB_AGENT_OK; sudo -n test -r /opt/crypto-checker/agent.py && echo CRYPTO_AGENT_OK'
```

**Đạt:** đủ WEB_AGENT_OK và CRYPTO_AGENT_OK.

```powershell
@'
import socket
import urllib.request
for ip in ('10.90.0.11','10.90.0.12','10.90.0.13'):
    for port in (80,9011,9012,9013):
        try:
            with socket.create_connection((ip,port), timeout=5):
                print(ip,port,'TCP_OK')
        except OSError as exc:
            print(ip,port,'FAIL',type(exc).__name__)
    try:
        with urllib.request.urlopen('http://'+ip+'/',timeout=8) as response:
            print(ip,'HTTP',response.status)
    except Exception as exc:
        print(ip,'HTTP_FAIL',type(exc).__name__)
'@ | ssh -F .\ops\pool141\management-config -o BatchMode=yes checker 'python3 -'
```

**Đạt:** 12 TCP_OK, 3 HTTP 200. TCP mở chỉ chứng minh kết nối; bước 7 mới kiểm chức năng.
Nếu agent/cổng thiếu, kiểm provisioning của pool; không deploy/recycle giữa cuộc thi.

## 6. Loại bridge bản cũ và kiểm tra collector

```powershell
Get-CimInstance Win32_Process -Filter "Name like 'python%'" |
    Where-Object { $_.CommandLine -match 'host_bridge.py|collect_checker.py' } |
    Select-Object ProcessId,CommandLine
```

**Đạt:** tất cả dùng `$Root` hiện tại; đúng một collector phục vụ hai lab.
Nếu bridge trỏ source cũ, sửa trong thời gian chuẩn bị, lúc không có job điều khiển đang chạy:

```powershell
& $Py -X utf8 .\khoi-dong\meko.py bridge remove
& $Py -X utf8 .\khoi-dong\meko.py bridge install
```

Hai lệnh này **gỡ bridge tự khởi động cũ, dừng bridge và cài/bật bản hiện tại**.
Nếu đã dùng bridge đúng thì bỏ qua. Cài đặt Startup không cần quyền Administrator.

Nếu không muốn cài tự khởi động, mở Terminal C và giữ chạy:

```powershell
Set-Location -LiteralPath 'C:\Users\Admin\Desktop\MekoDataCTF_dat\MekoDataCTF_dat'
& 'C:\Users\Admin\python.exe' -X utf8 .\khoi-dong\meko.py bridge
```

Chỉ chọn **install hoặc chạy foreground**, không bật hai bridge.

Terminal A — sau khi SSH bước 5 đạt, bật collector theo cấu hình:

```powershell
& $Py -X utf8 .\khoi-dong\meko.py collector start
& $Py -X utf8 .\khoi-dong\meko.py collector status
& $Py -X utf8 .\khoi-dong\meko.py status
Get-Content .\khoi-dong\logs\collector.log -Tail 20
```

**Đạt:** collector running, SSH OK; đúng hai lab. Nếu collector đã chạy sai source,
dừng nó trong thời gian chuẩn bị bằng `meko.py collector stop`, kiểm tra process rồi bật lại.
`Cannot acquire collector lock` cần kiểm tra process giữ lock; không tự xóa lock của process sống.

Kiểm tra bridge bằng token nội bộ, chỉ in trạng thái không in token:

```powershell
$BridgeToken = (Get-Content -Raw .\platform\ForcAD-demo\backend\.host-bridge-token).Trim()
$BridgeState = Invoke-RestMethod 'http://127.0.0.1:18090/status' -Headers @{'X-Bridge-Token'=$BridgeToken}
$BridgeState | Select-Object labs,pool,config_error,ssh,collector
Remove-Variable BridgeToken
```

**Đạt:** labs đúng hai bài, pool141, config_error rỗng, ssh.ok=true, collector.running=true.

## 7. Chạy 24 CHECK: 3 đội × 8 task

Lệnh chạy tuần tự, không dùng wildcard để tránh chạy nhầm file thư viện:

```powershell
$Checks = @(
    'full_rounds/idor.py', 'full_rounds/sqli.py', 'full_rounds/upload.py',
    'full_rounds/jwt.py', 'full_rounds/backup.py',
    'full_rounds_crypto/curveball.py', 'full_rounds_crypto/padding_oracle.py',
    'full_rounds_crypto/ecdsa_nonce.py'
)
$CheckResults = foreach ($Ip in @('10.90.0.11','10.90.0.12','10.90.0.13')) {
    foreach ($Checker in $Checks) {
        dc exec -T celery python "/checkers/$Checker" check $Ip | Out-Host
        $CheckerCode = $LASTEXITCODE
        [pscustomobject]@{IP=$Ip; Checker=$Checker; Code=$CheckerCode; Pass=($CheckerCode -eq 101)}
    }
}
$CheckResults | Format-Table -AutoSize
$CheckResults | Export-Csv -NoTypeInformation -Encoding UTF8 (Join-Path $Run 'checker-check.csv')
if (@($CheckResults | Where-Object { -not $_.Pass }).Count -gt 0) {
    throw 'Chưa đủ 24 CHECK đạt; chưa được mở thi.'
}
```

**Đạt:** 24 dòng Code=101. Trong giao thức checker, **101 là thành công**, không phải 0.
110 thường là lỗi transport/collector/SSH; 103/104 cần đọc public/private message để phân loại.
Không quy tất cả lỗi kết nối hạ tầng thành lỗi dịch vụ của đội.

## 8. Website, đội và đồng bộ token

### 8.1. Kiểm tra dependency và bật website

```powershell
Push-Location .\platform\MekoDataCTF_Website
npm ls archiver --depth=0
Pop-Location
```

**Đạt:** archiver có trong dependency trực tiếp. Nếu `(empty)`, sửa khai báo dependency
và nghiệm thu cài sạch ở bản riêng trước ngày thi. Không `npm ci` trên node_modules đang phục vụ.

Nếu website chưa chạy, Terminal B:

```powershell
Set-Location -LiteralPath 'C:\Users\Admin\Desktop\MekoDataCTF_dat\MekoDataCTF_dat\platform\MekoDataCTF_Website'
npm start
```

Giữ Terminal B mở. Nếu cổng đã dùng, kiểm tra tiến trình trước, không bật bản website thứ hai.

Terminal A:

```powershell
Get-NetTCPConnection -State Listen -LocalPort 3000 |
    Select-Object LocalAddress,LocalPort,OwningProcess
(Invoke-WebRequest -UseBasicParsing "$Website/" -TimeoutSec 15).StatusCode
(Invoke-WebRequest -UseBasicParsing "$Website/login" -TimeoutSec 15).StatusCode
```

**Đạt:** HTTP 200; website nghe trên IP dùng cho thí sinh/0.0.0.0 nếu cần LAN.

### 8.2. Chốt đủ 3 đội

```powershell
Start-Process "$Website/admin/teams"
```

Đăng nhập BTC website. Tạo tài khoản đội bằng luồng `/register` → tạo/vào đội;
phải có đủ team1/team2/team3 hoặc mapping ForcAD tương ứng. Kiểm tra thành viên,
đội trưởng, IP được bàn giao và không có hai đội trỏ cùng một đội ForcAD.

```powershell
Push-Location .\platform\MekoDataCTF_Website
node .\scripts\sync-forcad-tokens.js
Pop-Location
```

**Đạt:** 3 đội website, 3 đội ForcAD active, 0 vấn đề. Nếu cần đồng bộ, lệnh sau
**ghi token website sang ForcAD**; chỉ làm khi roster đã đúng:

```powershell
Push-Location .\platform\MekoDataCTF_Website
node .\scripts\sync-forcad-tokens.js --apply
node .\scripts\sync-forcad-tokens.js
Pop-Location
```

**Đạt cuối:** mọi đội báo token đã khớp, cần ghi 0, vấn đề 0.

### 8.3. Kiểm lịch mở scoreboard

```powershell
Start-Process "$Website/admin/schedule"
Start-Process "$Website/scoreboard"
```

Lịch đang lưu khi rà soát: thi 06/12/2026 08:00–17:00, UTC+7;
scoreboard khách mở 05/12/2026 08:00. Trước mốc đó, khách/thí sinh nhận 403 là đúng.
Để diễn tập, đổi lịch **trên bản diễn tập** qua `/admin/schedule`, ghi lại lịch gốc
để khôi phục ở bước 17. Phải nghiệm thu cả tài khoản đội thường, không chỉ tài khoản admin.

### 8.4. Kiểm tra từ một máy thí sinh khác

Trên máy BTC lấy IP LAN đúng card mạng thi:

```powershell
Get-NetIPConfiguration | Where-Object IPv4DefaultGateway |
    Select-Object InterfaceAlias,IPv4Address,IPv4DefaultGateway
```

**Trên máy thí sinh**, thay IP ví dụ bên dưới bằng IP vừa lấy:

```powershell
$BtcIp = 'THAY_BANG_IP_LAN_MAY_BTC'
Test-NetConnection -ComputerName $BtcIp -Port 3000
Start-Process "http://${BtcIp}:3000/login"
Test-NetConnection -ComputerName 10.90.0.11 -Port 22
Test-NetConnection -ComputerName 10.90.0.11 -Port 80
Test-NetConnection -ComputerName 10.90.0.11 -Port 9011
Test-NetConnection -ComputerName 10.90.0.11 -Port 9012
Test-NetConnection -ComputerName 10.90.0.11 -Port 9013
```

Lặp lại IP .12, .13; thử SSH bằng tài khoản đội được cấp:

```powershell
ssh team1@10.90.0.11 'whoami; hostname'
```

Máy thí sinh phải đăng nhập web, truy cập dịch vụ và SSH vá dịch vụ được.
SSH checker thành công trên BTC không thay thế kiểm tra từ máy thí sinh.
Nếu LAN/VPN không cho đi trực tiếp, BTC phải thống nhất phương án gateway và bảng cổng;
không gửi link 127.0.0.1 cho máy khác.

Gateway tùy chọn, chỉ bật nếu phương án thi dùng nó:

```powershell
& $Py -X utf8 .\khoi-dong\meko.py gateway start
& $Py -X utf8 .\khoi-dong\meko.py gateway status
```

## 9. Chạy regression trước diễn tập

Terminal A, từ `$Root`:

```powershell
Push-Location .\platform\MekoDataCTF_Website
node --test tests/teamName.test.js tests/incidents.test.js
Pop-Location
& $Py -X utf8 -m pytest labs/meko_boutique/tests/test_round_schedule.py -q
& $Py -X utf8 -m pytest labs/full_rounds/tests/test_sandbox.py -q
dc exec -T ticker python -m unittest discover -s /app/tests -q
```

Baseline ngày rà soát: lần lượt **18, 29, 8, 9 ca đạt**. Số ca có thể tăng khi thêm test.
Các test trên dùng app test/DB giả, không chứng minh sandbox thật đã sẵn sàng.
Nhóm test legacy `test_tick_flow.py`, `test_forcad_integration.py` hiện có lỗi import
layout cũ; không lấy kết quả của nhóm đó làm bằng chứng đã đạt.

# Phần B — diễn tập trên lượt thử riêng

**Từ đây có thao tác thay đổi lịch thi, cờ, điểm và archive.** Chỉ thực hiện khi chưa
có dữ liệu thi chính thức cần giữ, hoặc trên môi trường diễn tập riêng. Không chạy
trên cuộc thi đang diễn ra. Phải có backup ở bước 10 trước khi cấu hình/reset lượt.

## 10. Sao lưu và tạo phiên API quản trị

### 10.1. Backup PostgreSQL, tránh redirect nhị phân bằng PowerShell

```powershell
$DumpInside = "/tmp/meko-preflight-$Stamp.dump"
dc exec -T postgres pg_dump -U forcad -d forcad -Fc -f $DumpInside
if ($LASTEXITCODE -ne 0) { throw 'pg_dump thất bại.' }
docker cp "forcad-demo-postgres-1:$DumpInside" (Join-Path $Run 'forcad.dump')
if ($LASTEXITCODE -ne 0) { throw 'Không chép được dump ra máy BTC.' }
Get-Item -LiteralPath (Join-Path $Run 'forcad.dump') | Select-Object Name,Length
```

**Đạt:** dump có dung lượng >0. File chứa dữ liệu nội bộ/bí mật, không gửi cho thí sinh.

### 10.2. Backup SQLite và write-up

Trong cửa sổ website Terminal B, nhấn Ctrl+C và đợi process dừng để website/write-up
không thay đổi giữa lúc sao lưu. Không dừng Docker ở bước này.
Lệnh dưới áp dụng DB mặc định; nếu `.env` đặt DB_FILE, thay đường dẫn nguồn tương ứng.

```powershell
@'
import sqlite3, sys
from pathlib import Path
root, output = map(Path, sys.argv[1:3])
source = root / 'platform/MekoDataCTF_Website/data/mekodata.db'
target = output / 'website.sqlite3'
if target.exists():
    raise SystemExit('Refusing to overwrite backup')
with sqlite3.connect(source.as_uri()+'?mode=ro',uri=True) as src:
    with sqlite3.connect(target) as dst:
        src.backup(dst)
        print('SQLite integrity:',dst.execute('PRAGMA integrity_check').fetchone()[0])
'@ | & $Py -X utf8 - $Root $Run
if ($LASTEXITCODE -ne 0) { throw 'SQLite backup thất bại.' }
$WriteupDir = Join-Path $Root 'platform\MekoDataCTF_Website\data\writeups'
if (Test-Path -LiteralPath $WriteupDir) {
    Copy-Item -LiteralPath $WriteupDir -Destination (Join-Path $Run 'writeups') -Recurse
}
Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $Run 'forcad.dump'),(Join-Path $Run 'website.sqlite3') |
    Export-Csv -NoTypeInformation -Encoding UTF8 (Join-Path $Run 'backup-hashes.csv')
```

**Đạt:** integrity=ok, dump và SQLite có hash. Lưu `.env`, SSH key/config và bí mật lab
riêng trong kho BTC có kiểm soát; không gộp vào gói chia sẻ. Chép backup ra thiết bị/máy khác.
Sau đó bật lại `npm start` trong Terminal B.

### 10.3. Đăng nhập admin ForcAD bằng PowerShell

```powershell
$AdminCred = Get-Credential -UserName 'forcad' -Message 'Tài khoản quản trị ForcAD (khác BTC website)'
$AdminSession = New-Object Microsoft.PowerShell.Commands.WebRequestSession
$LoginBody = @{username=$AdminCred.UserName; password=$AdminCred.GetNetworkCredential().Password} | ConvertTo-Json
Invoke-RestMethod -Uri "$Forcad/api/admin/login/" -Method Post -WebSession $AdminSession `
    -Headers @{Origin=$Forcad} -ContentType 'application/json' -Body $LoginBody
Remove-Variable LoginBody,AdminCred

function Admin-Get([string]$Path) {
    Invoke-RestMethod -Uri "$Forcad/api/admin/$Path" -WebSession $AdminSession -TimeoutSec 20
}
function Admin-Post([string]$Path, $Data) {
    $Body = ConvertTo-Json -InputObject $Data -Depth 12
    Invoke-RestMethod -Uri "$Forcad/api/admin/$Path" -Method Post -WebSession $AdminSession `
        -Headers @{Origin=$Forcad} -ContentType 'application/json' -Body $Body -TimeoutSec 60
}
$State = Admin-Get 'round-control/'
$State | Select-Object running,slots,timing,can_start_slot,can_configure_timing
$State.round1 | Select-Object phase,lab,slot,tick
```

**Đạt:** login status=ok; đọc được trạng thái. Lấy mật khẩu BTC đã quản lý; không
in config chứa mật khẩu vào log. 403: kiểm tra đúng tài khoản ForcAD và Origin.

## 11. Cấu hình lượt diễn tập hai vòng

Nếu lượt đã có hai slot ready, không có cờ/điểm, có thể giữ nguyên.
Nếu cần tạo hai slot trên lượt mới:

```powershell
Admin-Post 'round-control/slots/' @{labs=@{'1'='full_rounds'; '2'='full_rounds_crypto'}}
$State = Admin-Get 'round-control/'
$State.slots
```

**Đạt:** đủ hai slot ready. 409 nghĩa trạng thái không cho đổi; đọc lỗi, không sửa SQL
để bỏ khóa. Nếu là lượt cũ cần giữ, dừng và lưu hồ sơ bằng bước 16 trước.

Có thể dùng lịch chính thức 10 tick × 5 phút/vòng để nghiệm thu đầy đủ. Để chạy thử
nhanh trước, dùng **5 tick × 2 phút/vòng, checker 60 giây**, khoảng 22 phút cộng nghỉ:

```powershell
$State = Admin-Get 'round-control/'
$SavedTiming = $State.timing
$SavedTiming | ConvertTo-Json | Set-Content -Encoding UTF8 (Join-Path $Run 'timing-before.json')
Admin-Post 'round-control/timing/' @{
    timing=@{tick_seconds=120; round_minutes=10; checker_seconds=60}
    expected=$State.timing
    archive_id=$State.round1.archive_id
}
```

**Đạt:** timing=120/10/60. Không dùng tick quá ngắn: mã yêu cầu ít nhất 60 giây
tấn công ngoài thời gian checker. Bản thử nhanh không thay thế một lần chạy theo lịch thật.

## 12. Mở Round 1 và xác nhận PUT/GET thật

Trước khi bấm mở, bước 5–8 phải đạt, collector vẫn sống:

```powershell
& $Py -X utf8 .\khoi-dong\meko.py status
Admin-Post 'round-control/slots/' @{slot=1}
```

**Đạt:** running=true, phase chuyển preview → tick thi. Theo dõi tối đa 40 lần:

```powershell
for ($Poll=1; $Poll -le 40; $Poll++) {
    $State = Admin-Get 'round-control/'
    $State.round1 | Select-Object lab,phase,tick,deadline,error
    if ($State.round1.phase -notin @('ready','preview')) { break }
    Start-Sleep -Seconds 3
}
dc exec -T postgres psql -X -U forcad -d forcad -c 'SELECT tick,COUNT(*) AS placements,COUNT(flag_id) AS flags_placed FROM MekodataPlacements GROUP BY tick ORDER BY tick;'
```

**Đạt:** tick đầu Web có **15 flag đã đặt** = 3 đội × 5 task. PUT có thể hoàn thành
dần, cần đợi retry; nếu không đủ thì xem collector/ticker, không coi mới có tick là đạt.

```powershell
dc logs --tail 40 ticker celery
Get-Content .\khoi-dong\logs\collector.log -Tail 25
dc exec -T postgres psql -X -U forcad -d forcad -c 'SELECT team_id,task_id,status,checks,checks_passed,public_message FROM TeamTasks ORDER BY team_id,task_id;'
```

Chờ hết một tick/chấm cuối tick, kiểm SLA:

```powershell
dc exec -T postgres psql -X -U forcad -d forcad -c 'SELECT * FROM MekodataSLA ORDER BY tick,team_id;'
```

**Đạt:** đủ kết quả cho các đội/task và trạng thái UP khi dịch vụ chưa bị tắt.
Verify thực hiện CHECK và GET; phải đối chiếu cả kết quả chấm, không chỉ số flag đã tạo.

## 13. Kiểm nộp cờ qua website bằng tài khoản đội

### 13.1. Tạo phiên đội team1

Tài khoản dưới đây phải là thành viên/đội trưởng team1, không dùng admin BTC:

```powershell
$TeamCred = Get-Credential -Message 'Email và mật khẩu thành viên team1'
$TeamSession = New-Object Microsoft.PowerShell.Commands.WebRequestSession
$LoginPage = Invoke-WebRequest -UseBasicParsing "$Website/login" -WebSession $TeamSession
$Csrf = [regex]::Match($LoginPage.Content,'name="_csrf"\s+value="([^"]+)"').Groups[1].Value
if (-not $Csrf) { throw 'Không lấy được CSRF form login.' }
$LoginResult = Invoke-WebRequest -UseBasicParsing "$Website/login" -Method Post -WebSession $TeamSession `
    -Body @{email=$TeamCred.UserName; password=$TeamCred.GetNetworkCredential().Password; _csrf=$Csrf}
Remove-Variable TeamCred,Csrf
$LoginPath = if ($LoginResult.BaseResponse.ResponseUri) {
    $LoginResult.BaseResponse.ResponseUri.AbsolutePath
} else {
    $LoginResult.BaseResponse.RequestMessage.RequestUri.AbsolutePath
}
if ($LoginPath -eq '/login') {
    throw 'Vẫn ở trang login; kiểm tra đăng nhập.'
}
$TeamPage = Invoke-WebRequest -UseBasicParsing "$Website/team" -WebSession $TeamSession
$TeamCsrf = [regex]::Match($TeamPage.Content,'name="_csrf"\s+value="([^"]+)"').Groups[1].Value
if (-not $TeamCsrf) { throw 'Không lấy được CSRF mới sau đăng nhập.' }

function Submit-TestFlag([string]$Value) {
    $Payload = ConvertTo-Json -InputObject @{flags=@($Value)} -Compress
    Invoke-RestMethod "$Website/scoreboard/submit" -Method Post -WebSession $TeamSession `
        -Headers @{'X-CSRF-Token'=$TeamCsrf} -ContentType 'application/json' -Body $Payload
}
```

Phiên login được regenerate, nên **phải lấy CSRF mới** sau đăng nhập.
Nếu chưa mở scoreboard theo lịch, sửa lịch bản diễn tập ở bước 8.3 trước.

### 13.2. Lấy flag diễn tập bằng quyền BTC, không in giá trị ra terminal

Đoạn này chỉ kiểm đường truyền nộp cờ/chấm điểm, **không thay thế kiểm thử khai thác lỗ hổng**.
Dùng cờ của team2 cho team1 nộp, cờ team3 để thử hết hạn, cờ team1 để thử tự nộp.
Chạy khi Web đang trong tick; nếu sát cuối tick thì đợi tick tiếp theo rồi lấy lại.

```powershell
$TickBefore = (Admin-Get 'round-control/').round1.tick
$FlagOther = (dc exec -T postgres psql -X -qAt -U forcad -d forcad -c "SELECT f.flag FROM Flags f JOIN Teams t ON t.id=f.team_id WHERE t.name='team2' AND f.round=$TickBefore ORDER BY f.id DESC LIMIT 1;" | Out-String).Trim()
$FlagOwn = (dc exec -T postgres psql -X -qAt -U forcad -d forcad -c "SELECT f.flag FROM Flags f JOIN Teams t ON t.id=f.team_id WHERE t.name='team1' AND f.round=$TickBefore ORDER BY f.id DESC LIMIT 1;" | Out-String).Trim()
$FlagForExpiry = (dc exec -T postgres psql -X -qAt -U forcad -d forcad -c "SELECT f.flag FROM Flags f JOIN Teams t ON t.id=f.team_id WHERE t.name='team3' AND f.round=$TickBefore ORDER BY f.id DESC LIMIT 1;" | Out-String).Trim()
if (-not $FlagOther -or -not $FlagOwn -or -not $FlagForExpiry) { throw 'Chưa đủ flag để test.' }
```

### 13.3. Nộp đúng, trùng, của mình, sai

Receiver có rate limit 2 request/giây/token; cách 1 giây giữa các ca:

```powershell
Submit-TestFlag $FlagOther
Start-Sleep -Seconds 1
Submit-TestFlag $FlagOther
Start-Sleep -Seconds 1
Submit-TestFlag $FlagOwn
Start-Sleep -Seconds 1
Submit-TestFlag 'THIS_IS_NOT_A_VALID_FLAG'
```

**Đạt:**

1. Lần đầu cờ team2 được accepted cho team1; first blood mặc định Attack +2 nếu chưa ai nộp.
2. Lần hai cùng cờ, cùng đội bị từ chối trùng; không cộng thêm điểm.
3. Cờ của chính team1 bị từ chối.
4. Chuỗi sai bị từ chối, API không trả HTML/500.

HTTP 200 chưa có nghĩa flag accepted: phải đọc thông báo từng kết quả.
Response có thể chứa lại flag: không chia sẻ log này.

### 13.4. Thử hết hạn đúng theo chế độ hai slot

Ở chế độ hai slot hiện tại, flag chỉ hợp lệ trong **tick sinh cờ**.
Đợi sang tick sau, không đổi SQL để ép hết hạn:

```powershell
$Advanced = $false
for ($Poll=1; $Poll -le 100; $Poll++) {
    $State = Admin-Get 'round-control/'
    if ($State.round1.tick -gt $TickBefore) { $Advanced=$true; break }
    if ($State.round1.phase -eq 'finished') { break }
    Start-Sleep -Seconds 5
}
if (-not $Advanced) { throw 'Chưa sang tick mới; không kết luận ca hết hạn.' }
Submit-TestFlag $FlagForExpiry
```

**Đạt:** flag chưa từng nộp của tick cũ bị từ chối hết hạn, không cộng điểm.

### 13.5. Đối chiếu DB và giao diện

```powershell
dc exec -T postgres psql -X -U forcad -d forcad -c 'SELECT attacker_id,flag_id,COUNT(*) FROM StolenFlags GROUP BY attacker_id,flag_id HAVING COUNT(*)>1;'
dc exec -T postgres psql -X -U forcad -d forcad -c 'SELECT event_type,COUNT(*) FROM MekodataBattleEvents GROUP BY event_type ORDER BY event_type;'
Start-Process "$Website/scoreboard"
```

**Đạt:** truy vấn trùng trả 0 dòng; có sự kiện request nộp cờ; bảng điểm đúng đội nhận điểm.
Lặp lại đăng nhập/nộp cờ với team2 và team3, lấy cờ mới của đội khác ở tick hiện tại.
Không dùng lại phiên team1 để chứng minh team2/3 hoạt động.

## 14. Pause/resume và mất collector

### 14.1. Pause/resume

```powershell
Admin-Post 'round-control/' @{running=$false}
for ($Poll=1; $Poll -le 30; $Poll++) {
    $State = Admin-Get 'round-control/'
    if ($State.round1.phase -in @('paused','ready','finished')) { break }
    Start-Sleep -Seconds 3
}
$PausedTick = $State.round1.tick
$State.round1 | Select-Object phase,tick,remaining
Start-Sleep -Seconds 10
$State = Admin-Get 'round-control/'
if ($State.round1.tick -ne $PausedTick) { throw 'Tick tăng khi đang dừng.' }
```

**Đạt:** running=false, trạng thái ổn định, tick không tự tăng trong lúc dừng.
Nếu phase=finished thì không resume vòng đã hoàn tất, chuyển bước 15.

```powershell
Admin-Post 'round-control/slots/' @{slot=1}
(Admin-Get 'round-control/').round1 | Select-Object phase,tick,deadline
```

**Đạt:** tiếp tục vòng 1, không xóa điểm/flag, không quay về tick đầu.

### 14.2. Mất collector — chỉ trên lượt diễn tập

Nên thực hiện khi round đã dừng và chờ checker hoàn tất để không gây mất điểm ngoài ý muốn:

```powershell
Admin-Post 'round-control/' @{running=$false}
```

Đợi state paused/ready/finished như vòng lặp trên rồi:

```powershell
& $Py -X utf8 .\khoi-dong\meko.py collector stop
dc exec -T celery python /checkers/full_rounds/idor.py check 10.90.0.11
$TransportCode = $LASTEXITCODE
"Collector stopped, checker code: $TransportCode"
& $Py -X utf8 .\khoi-dong\meko.py collector start
dc exec -T celery python /checkers/full_rounds/idor.py check 10.90.0.11
$RecoveredCode = $LASTEXITCODE
"Collector recovered, checker code: $RecoveredCode"
```

**Đạt:** khi dừng trả 110, khi bật lại trả 101; không cần reset database.
Sau khôi phục chạy lại bước 7, rồi resume slot 1 nếu chưa finished.

## 15. Chuyển Round 2 và kiểm Crypto

Cho Round 1 kết thúc tự nhiên. Không dùng reset để rút ngắn vòng:

```powershell
for ($Poll=1; $Poll -le 400; $Poll++) {
    $State = Admin-Get 'round-control/'
    $State.round1 | Select-Object lab,phase,tick
    if ($State.round1.phase -eq 'finished') { break }
    Start-Sleep -Seconds 10
}
if ($State.round1.phase -ne 'finished') { throw 'Round 1 chưa finished; kiểm tra có đang paused không.' }
Admin-Post 'round-control/' @{running=$false}
Admin-Post 'round-control/slots/' @{slot=2}
```

**Đạt:** Crypto preview → thi, điểm/token vòng 1 giữ nguyên; 3 task Crypto active.
Nếu 409 vì checker chưa hoàn tất, đợi rồi đọc lại trạng thái; không spam lệnh start.

```powershell
dc exec -T postgres psql -X -U forcad -d forcad -c 'SELECT name,checker,active FROM Tasks ORDER BY id;'
dc exec -T postgres psql -X -U forcad -d forcad -c 'SELECT tick,COUNT(flag_id) AS flags_placed FROM MekodataPlacements GROUP BY tick ORDER BY tick;'
```

**Đạt:** tick Crypto có **9 flag** = 3 đội × 3 task. Tick tổng tiếp sau vòng Web;
với lịch chuẩn 10 tick/vòng là tick 11, lịch thử 5 tick/vòng là tick 6.
Lặp bước 13 bằng cờ tick Crypto hiện tại và kiểm nộp/điểm đúng đội.
Đợi Crypto finished bằng vòng lặp tương tự, rồi chuyển bước 16.

## 16. Đóng, lưu và kiểm tệp kết quả

```powershell
Admin-Post 'round-control/' @{running=$false}
$State = Admin-Get 'round-control/'
$State.round1 | Select-Object phase,lab,tick
```

**Đạt:** lượt dừng và đã finished, hoặc paused ổn định nếu BTC chủ động kết thúc diễn tập sớm.
Đợi mọi checker hoàn tất, rồi:

```powershell
$Archived = Admin-Post 'round1/archive/' @{confirm='ARCHIVE ROUND1'}
$ArchiveId = $Archived.archive_id
if (-not $ArchiveId) { throw 'Chưa có archive_id.' }
$ArchiveId | Set-Content -Encoding utf8 (Join-Path $Run 'archive-id.txt')
& $Py -X utf8 .\khoi-dong\export_battle_log.py --archive-id $ArchiveId --output (Join-Path $Run 'battle-log.json')
if ($LASTEXITCODE -ne 0) { throw 'Xuất battle log thất bại.' }
$Report = Get-Content -Raw (Join-Path $Run 'battle-log.json') | ConvertFrom-Json
$Report.summary
Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $Run 'battle-log.json')
```

**Đạt:** archive_id có, JSON đọc được, có capture diễn tập và sự kiện đúng/sai/trùng/hết hạn.
Kiểm số capture đối chiếu với các lần accepted; flag sai/trùng không tạo capture mới.
Battle log chia sẻ khác archive JSON nội bộ (archive nội bộ có thể chứa token/flag).

Kiểm write-up và sự cố bằng tài khoản thật trên bản diễn tập:

```powershell
Start-Process "$Website/team"
Start-Process "$Website/admin/writeups"
Start-Process "$Website/admin/incidents"
```

Thực hiện và ghi đạt/không đạt:

1. Team1 nộp một ZIP thử, BTC tải lại, đối chiếu SHA-256 bằng Get-FileHash.
2. Team2 không được tải/xóa write-up hay xem sự cố riêng của team1.
3. Team1 gửi sự cố và đính kèm; BTC phản hồi, cập nhật trạng thái; team1 đọc được.
4. Ghi chú nội bộ BTC không hiện cho đội.
5. BTC xuất roster CSV/XLSX, write-up ZIP và battle JSON; mở lại được từng tệp.

Không dùng file ZIP chứa bí mật hoặc dữ liệu cá nhân thật làm mẫu kiểm thử.

## 17. Nghiệm thu phục hồi ở container riêng

Thực hiện trước ngày thi, đủ dung lượng; không restore vào database đang thi.
Container test không publish port và không nối mạng, nên không dùng được từ bên ngoài:

```powershell
$RestoreName = "meko-restore-$Stamp"
docker run --name $RestoreName --network none -e POSTGRES_HOST_AUTH_METHOD=trust `
    -e POSTGRES_USER=forcad -e POSTGRES_DB=forcad -d postgres:13.4-alpine
if ($LASTEXITCODE -ne 0) { throw 'Không tạo được container restore riêng.' }
$RestoreReady = $false
for ($Attempt=1; $Attempt -le 30; $Attempt++) {
    docker exec $RestoreName pg_isready -U forcad
    if ($LASTEXITCODE -eq 0) { $RestoreReady=$true; break }
    Start-Sleep -Seconds 2
}
if (-not $RestoreReady) { throw 'Container restore chưa sẵn sàng.' }
docker cp (Join-Path $Run 'forcad.dump') "${RestoreName}:/tmp/forcad.dump"
docker exec $RestoreName pg_restore -U forcad -d forcad --exit-on-error /tmp/forcad.dump
if ($LASTEXITCODE -ne 0) { throw 'Restore PostgreSQL thất bại.' }
docker exec $RestoreName psql -X -U forcad -d forcad -c 'SELECT COUNT(*) FROM Teams;'
docker exec $RestoreName psql -X -U forcad -d forcad -c 'SELECT COUNT(*) FROM Tasks;'
docker stop $RestoreName
```

**Đạt:** restore không lỗi, số đội/task phù hợp thời điểm backup bước 10.
Đây là backup **trước diễn tập**, không mong có capture tạo sau lúc backup.
Container được giữ ở trạng thái dừng để đối chiếu; chỉ xóa đúng container restore sau nghiệm thu.
Kiểm bản sao SQLite và các file write-up backup, không sửa bản gốc:

```powershell
Copy-Item -LiteralPath (Join-Path $Run 'website.sqlite3') -Destination (Join-Path $Run 'website-restore.sqlite3')
@'
import hashlib, sqlite3, sys
from pathlib import Path
folder = Path(sys.argv[1])
with sqlite3.connect((folder/'website-restore.sqlite3').as_uri()+'?mode=ro', uri=True) as db:
    print('integrity:',db.execute('PRAGMA integrity_check').fetchone()[0])
    for table in ('users','teams','members','writeups','incidents'):
        print(table,db.execute('SELECT COUNT(*) FROM '+table).fetchone()[0])
    missing = 0
    for team_id, stored_name in db.execute('SELECT team_id,stored_name FROM writeups'):
        file = folder/'writeups'/str(team_id)/stored_name
        if not file.is_file():
            missing += 1
    print('missing_writeup_files:',missing)
    if missing:
        raise SystemExit(1)
'@ | & $Py -X utf8 - $Run
if ($LASTEXITCODE -ne 0) { throw 'Backup SQLite/write-up chưa đầy đủ.' }
```

**Đạt:** integrity=ok, missing_writeup_files=0; số lượng phù hợp lúc backup.
Đây là kiểm phục hồi dữ liệu. Để nghiệm thu đầy đủ cả ứng dụng, dựng website ở thư mục
riêng với bản sao DB và write-up, port khác, FORCAD_URL trỏ môi trường diễn tập và
kiểm đăng nhập/tải tệp. Không coi kiểm integrity/count là đã thử giao diện phục hồi.

# Phần C — trả về cấu hình thi và kiểm trước giờ mở

## 18. Tạo lượt mới sạch sau diễn tập, khôi phục timing chính thức

**Lệnh restart dưới đây lưu/giữ hồ sơ diễn tập và xóa điểm/cờ đang hoạt động để chơi lại.**
Chỉ chạy sau khi đã lưu/download hồ sơ ở bước 16; không dùng giữa cuộc thi chính thức.
Restart có thời gian chờ tối thiểu sau dừng; nếu 409, đọc thông báo và đợi đủ rồi chạy lại.

```powershell
Admin-Post 'round-control/' @{running=$false}
Start-Sleep -Seconds 60
$Restarted = Admin-Post 'round1/restart/' @{confirm='RESTART ROUND1'}
$State = Admin-Get 'round-control/'
$State.round1 | Select-Object phase,lab,slot,tick
```

**Đạt:** ready, slot 1, tick=0, running=false; hai slot vẫn được giữ.
Đặt lịch chuẩn của cấu hình đang dùng (nếu BTC chọn lịch khác, nhập lịch đã duyệt):

```powershell
$State = Admin-Get 'round-control/'
Admin-Post 'round-control/timing/' @{
    timing=@{tick_seconds=300; round_minutes=50; checker_seconds=60}
    expected=$State.timing
    archive_id=$State.round1.archive_id
}
dc exec -T postgres psql -X -U forcad -d forcad -c 'SELECT COUNT(*) AS live_flags FROM Flags;'
dc exec -T postgres psql -X -U forcad -d forcad -c 'SELECT COUNT(*) AS live_captures FROM StolenFlags;'
dc exec -T postgres psql -X -U forcad -d forcad -c 'SELECT id,created_at FROM MekodataArchives ORDER BY created_at DESC;'
```

**Đạt:** live_flags=0, live_captures=0, archive diễn tập vẫn còn; timing=300/50/60.
Preview hiện trong source là 60 giây; nếu thể lệ cần 10 phút phải sửa/kiểm thử riêng,
không cho rằng API timing này thay được preview.

Khôi phục lịch website và chốt roster:

```powershell
Start-Process "$Website/admin/schedule"
Start-Process "$Website/admin/teams"
```

Đặt lại ngày/giờ thật UTC+7, hạn đăng ký, khóa đăng ký khi roster đã chốt. Kiểm 3 đội,
mapping và đồng bộ token lại bước 8. Không xóa write-up/sự cố diễn tập trên dữ liệu thật
nếu chưa có phương án lưu riêng; website hiện chưa gắn write-up theo competition_id.

## 19. Checklist 30 phút trước thi

```powershell
Set-Location -LiteralPath $Root
docker version
dc ps -a
& $Py -X utf8 .\khoi-dong\meko.py status
$State = Admin-Get 'round-control/'
$State | Select-Object running,slots,timing
$State.round1 | Select-Object phase,lab,slot,tick,error
Get-PSDrive C,D | Select-Object Name,Free,Used
Get-Date -Format o
w32tm /query /status
```

Chạy lại bước 7 (24 CHECK) và bước 8.4 từ một máy thí sinh. Đồng bộ giờ BTC/VM;
không sửa giờ giữa lượt đang thi. Không cài/update/build hoặc đổi mật khẩu sát giờ mở
nếu chưa có thời gian kiểm lại.

Chỉ mở thi khi tất cả ô đạt:

- [ ] Một workspace đang phục vụ website/bridge/collector/Docker, không dùng nhầm bản cũ.
- [ ] Docker đủ dịch vụ; database và API sẵn sàng.
- [ ] SSH không tương tác thành công; đúng một collector chạy cả hai lab.
- [ ] 24/24 CHECK trả 101; diễn tập đã chứng minh PUT/GET cho 15 Web + 9 Crypto.
- [ ] Đủ 3 đội website/ForcAD/VM, token khớp; mỗi đội đăng nhập và nộp được.
- [ ] Máy thí sinh truy cập website, dịch vụ và SSH vá được.
- [ ] Thể lệ tính điểm, first blood, SLA, hết hạn theo tick, hòa điểm, hạn write-up đã công bố.
- [ ] Hai slot ready, tick đầu=0, chưa có cờ/điểm của lượt chính thức.
- [ ] Timing/lịch/preview đúng thể lệ; không còn timing thử 120 giây.
- [ ] Backup có ngoài máy thi, restore đã thử, người trực BTC/kênh sự cố rõ ràng.
- [ ] Đã thử khởi động sau reboot trước ngày thi, biết xử lý lỗi Docker VHDX.

**Đúng giờ mở chính thức**, sau khi BTC cho phép:

```powershell
Admin-Post 'round-control/slots/' @{slot=1}
```

Không chạy lệnh này chỉ để “xem thử nút có hoạt động” trong 30 phút chờ thi.

## 20. Bảng chẩn đoán nhanh

| Triệu chứng | Kiểm tra / xử lý trước |
|---|---|
| Không có Docker Server | Bước 2; log VHDX/WSL, không factory reset. |
| Trang chính 200, API 502 | `dc logs --tail 40 initializer postgres rabbitmq admin-api client-api`. |
| SSH timeout | Sandbox/VPN/management hop của pool141; chưa mở round. |
| CHECK 110 | Process collector, log collector, đúng lab và source, SSH agent. |
| CHECK 103/104 | Public/private message, cổng dịch vụ, app/agent; chưa kết luận là lỗi đội. |
| Có tick nhưng ít/không có flag | Placements theo tick và log ticker/collector; đợi PUT retry có giới hạn. |
| Scoreboard 403 | Lịch mở trước thi 1 ngày; thử đúng tài khoản; không đổi Docker. |
| Submit 401 | Chưa login/vào đội; không sửa token frontend. |
| Submit 403 | CSRF mới sau login hoặc lịch scoreboard chưa mở. |
| Submit 429 | Chờ >=1s, không vòng lặp nộp liên tục; rate limit 2 request/s/token. |
| Invalid team token | Mapping và sync token cả 3 đội, website đúng database. |
| Start/configure/restart 409 | Đọc trạng thái, checker đang chạy/lượt chưa lưu/chưa đủ thời gian chờ; không ép SQL. |
| Chạy lại PowerShell báo thiếu biến/hàm | Nạp lại bước 1; đăng nhập API lại bước 10.3. |
| UnicodeEncodeError tiếng Việt | Dùng Python `-X utf8`, PYTHONUTF8=1. |
| Thiếu module archiver | Dependency chưa được đóng gói đúng; sửa và thử cài sạch ở bản riêng. |

## Mẫu biên bản nghiệm thu

```text
Ngày/giờ (UTC+7):
Người kiểm tra / người duyệt BTC:
Commit/bản source:
Pool / IP gateway quản trị:
3 đội và mapping đã đối chiếu:
24 CHECK:        /24 đạt
Web PUT/GET:    /15 cặp đội-task đạt
Crypto PUT/GET: /9 cặp đội-task đạt
Nộp đúng / trùng / của mình / sai / hết hạn: đạt hoặc lỗi cụ thể
Pause/resume / mất collector / chuyển round: đạt hoặc lỗi cụ thể
Archive ID diễn tập:
Đường dẫn backup và kết quả restore:
Timing chính thức / preview / lịch website:
Lỗi còn lại và người chịu trách nhiệm:
Quyết định: CHO MỞ / CHƯA CHO MỞ
```
