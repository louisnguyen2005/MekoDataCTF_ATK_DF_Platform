# Khởi động MekoDataCTF trên Windows

Hướng dẫn này dùng PowerShell cho workspace pool 145. Website mở tại `http://127.0.0.1:3000/`. ForcAD mở tại `http://127.0.0.1:18080/`.

## 1. Vào thư mục nguồn và bật Docker Desktop

```powershell
Set-Location 'C:\Users\Admin\Desktop\MekoDataCTF\MekoDataCTF'
Start-Process -FilePath 'C:\Program Files\Docker\Docker\Docker Desktop.exe' -WindowStyle Hidden
```

Chờ Docker Desktop khởi động xong, rồi chạy các lệnh kiểm tra. `docker info` cần in `linux`.

```powershell
docker info --format '{{.OSType}}'
docker compose version
node --version
ssh -V
```

## 2. Khởi động ForcAD để xem giao diện và dữ liệu local

Nếu cổng `18080` đang được dùng, kiểm tra container nào đang giữ cổng trước khi khởi động. Trên máy này, bản ForcAD cũ dùng `forcad-demo-nginx-1`. Nếu kết quả xác nhận đúng container của bản cũ, dừng riêng container đó bằng `docker stop forcad-demo-nginx-1`.

```powershell
docker ps --format '{{.Names}} {{.Ports}}' | Select-String ':18080->'
```

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\windows\start-windows.ps1 -DashboardOnly
```

Lệnh này dùng dữ liệu PostgreSQL sẵn có trong workspace. Compose khởi động PostgreSQL, Redis, RabbitMQ, Nginx và các dịch vụ mà Nginx cần. Script cũng bật cầu nối Windows trên `127.0.0.1:18090` nếu cổng còn trống. Lần dựng image đầu tiên có thể mất vài phút.

Nếu muốn gõ từng lệnh Compose trực tiếp, dùng khối dưới đây thay cho lệnh PowerShell ở trên.

```powershell
$compose = @('-p','mekodatactf-pool145','-f','platform/ForcAD-demo/docker-compose.yml','-f','windows/compose.windows.yml')
$savedKey = $env:MEKO_BRIDGE_SSH_KEY
try {
    $env:MEKO_BRIDGE_SSH_KEY = (Resolve-Path '.\platform\ForcAD-demo\docker_config\bridge\no-ssh-key').Path
    docker compose @compose config --quiet
    docker compose @compose up -d --build postgres redis rabbitmq nginx
} finally {
    $env:MEKO_BRIDGE_SSH_KEY = $savedKey
}
```

Kiểm tra trạng thái và HTTP từ thư mục nguồn.

```powershell
$compose = @('-p','mekodatactf-pool145','-f','platform/ForcAD-demo/docker-compose.yml','-f','windows/compose.windows.yml')
docker compose @compose ps -a
curl.exe -sS -o NUL -w 'ForcAD HTTP %{http_code}\n' http://127.0.0.1:18080/
curl.exe -fsS http://127.0.0.1:18080/api/client/health/
```

Trang chủ cần trả HTTP `200` và API cần trả `{"status":"ok"}`. Nếu API trả `502` ngay sau khi bật, đợi PostgreSQL và RabbitMQ sẵn sàng rồi kiểm tra lại. Nếu lỗi kéo dài, xem log theo tên dịch vụ. `bridge` có thể báo thiếu key khi đang dùng `-DashboardOnly`.

```powershell
docker compose @compose logs --tail 80 postgres nginx client-api admin-api bridge
```

Nếu đã chạy Compose trực tiếp và quản trị báo gateway lỗi `503`, mở PowerShell riêng để chạy cầu nối Windows. Giữ cửa sổ này mở trong lúc dùng cầu nối.

```powershell
Set-Location 'C:\Users\Admin\Desktop\MekoDataCTF\MekoDataCTF'
$env:MEKO_BRIDGE_BIND = '127.0.0.1'
python -I .\windows\bridge.windows.py
```

Nếu đã thấy cổng `18090` khi chạy `Get-NetTCPConnection -LocalPort 18090 -State Listen`, xem nhật ký tại `khoi-dong\logs\bridge.log`. Cả nút **Bật bộ cờ** và **Thêm gateway trung gian** đều cần SSH pool 145 hoạt động.

## 3. Khởi động website đăng ký

Mở PowerShell thứ hai và chạy từ thư mục nguồn.

```powershell
Set-Location 'C:\Users\Admin\Desktop\MekoDataCTF\MekoDataCTF'
powershell -NoProfile -ExecutionPolicy Bypass -File .\windows\start-website-windows.ps1
curl.exe -sS -o NUL -w 'Website HTTP %{http_code}\n' http://127.0.0.1:3000/
```

Script chạy Node ở nền và ghi log vào `windows\website.log` và `windows\website.error.log`. Nếu muốn xem log trực tiếp hoặc dừng bằng `Ctrl+C`, chạy lệnh sau trong PowerShell thay cho script nền.

```powershell
Set-Location 'C:\Users\Admin\Desktop\MekoDataCTF\MekoDataCTF\windows'
node -r ./website.windows.cjs ../platform/MekoDataCTF_Website/app.js
```

Nếu thiếu `node_modules` hoặc vừa đổi phiên bản Node, cài lại dependency từ hai file lock, rồi chạy lại bước 3. File `.env` của website nằm trong `platform\MekoDataCTF_Website`. Với bản sao mới, có thể tạo từ `.env.example` và điền cấu hình của máy trước khi chạy.

```powershell
Set-Location 'C:\Users\Admin\Desktop\MekoDataCTF\MekoDataCTF'
npm.cmd ci --prefix .\platform\MekoDataCTF_Website
npm.cmd ci --prefix .\windows\website-deps
Get-Content .\windows\website.error.log -Tail 40
```

## 4. Xác nhận cấu hình SSH của pool 145

Bridge dùng chung parser và logic trong `khoi-dong/`. Trên Windows, cấu hình
được chọn tự động từ `windows/cau-hinh.windows.conf` và `windows/ops/<pool>/`.

SSH của Windows nằm ở `C:\Users\Admin\.ssh`. Bridge cần file `pool-id-145-management-key` do CyberRange cấp. File có hậu tố `-user-key` thuộc cấu hình truy cập của thí sinh. Khi thiếu key quản trị, dùng bước 2 để mở ForcAD local.

Các lệnh sau chỉ kiểm tra file và cấu hình OpenSSH trên máy. `ssh -G` in cấu hình áp dụng cho alias `checker` mà không mở kết nối.

```powershell
Set-Location 'C:\Users\Admin\Desktop\MekoDataCTF\MekoDataCTF'
$key = 'C:/Users/Admin/.ssh/pool-id-145-management-key'
Test-Path -LiteralPath $key -PathType Leaf
ssh -G -F .\windows\ops\pool145\management-config checker |
    Select-String '^(identityfile|userknownhostsfile|stricthostkeychecking) '
```

Nếu `Test-Path` trả `True`, OpenSSH phải hiển thị đúng đường dẫn `IdentityFile`, file `windows/ops/pool145/known-hosts` và kiểm tra host key ở trạng thái bật. Nếu key quản trị chính thức nằm ở vị trí khác, launcher nhận đường dẫn từ biến `MEKO_BRIDGE_SSH_KEY`. Khi dùng OpenSSH trực tiếp, `IdentityFile` lấy từ `management-config`.

### Dùng lại kết nối SSH tới máy checker

Cấu hình nằm trong `windows/ops/pool145/management-config`, ở khối `Match originalhost checker localuser root`. Bridge Docker dùng `ControlMaster auto` và giữ kết nối SSH trong 5 phút sau phiên cuối. Lượt kiểm tra SSH định kỳ của bridge sẽ mở lại kết nối khi cần. Xác minh từ PowerShell bằng lệnh sau. Kết quả `Master running` cho biết kết nối sẵn sàng để collector dùng lại.

```powershell
docker exec mekodatactf-pool145-bridge-1 ssh -F /run/meko/ssh/d7e45015f7439f30eae909c8/config -O check checker
```

Bridge tạo đường dẫn cấu hình này theo đường dẫn cấu hình pool trong container.

Khi cần hoàn tác, bỏ khối `Match` trên và chờ lượt kiểm tra SSH tiếp theo của bridge nạp lại cấu hình.

## 5. Dừng ForcAD local

Lệnh `stop` chỉ dừng container thuộc dự án Compose Windows này. Lần khởi động tiếp theo dùng lại bước 2.

```powershell
Set-Location 'C:\Users\Admin\Desktop\MekoDataCTF\MekoDataCTF'
docker compose -p mekodatactf-pool145 -f platform/ForcAD-demo/docker-compose.yml -f windows/compose.windows.yml stop
```

## Kết quả kiểm tra ngày 23/11/2026

Container `forcad-demo-nginx-1` của bản cũ đã dừng. Container `mekodatactf-pool145-nginx-1` của workspace này đã nhận cổng `18080`. Trang ForcAD và website đăng ký đều trả HTTP `200`, API ForcAD trả `{"status":"ok"}`. OpenSSH đọc đúng đường dẫn `C:/Users/Admin/.ssh/pool-id-145-management-key`, nhưng file key quản trị còn thiếu nên chưa kiểm tra kết nối SSH đến CyberRange.
