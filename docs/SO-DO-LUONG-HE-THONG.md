# Sơ đồ luồng hệ thống MekoDataCTF

Tài liệu lần theo file nào gọi file nào từ lúc bật hệ thống tới lúc tắt. Sơ đồ dùng chữ và mũi tên. Parser và logic bridge dùng chung; Linux dùng `khoi-dong/cau-hinh.conf` + `ops/`, Windows dùng `windows/cau-hinh.windows.conf` + `windows/ops/`.

## 1. Bản đồ thư mục

```text
atk_def_platform/
├── khoi-dong/                         # CLI bật/tắt và bridge trên máy chủ
│   ├── meko.py                        # Điều phối server, flag, round, gateway
│   ├── cau_hinh.py                    # Chọn cấu hình theo OS, tạo kế hoạch gateway
│   ├── host_bridge.py                 # HTTP bridge máy chủ, 127.0.0.1:18090
│   └── procs.py                       # Docker, SSH, tiến trình nền, IP LAN
├── platform/ForcAD-demo/              # Backend thi đấu và dashboard ForcAD
│   ├── docker-compose.yml             # Các container
│   ├── backend/                       # API, ticker, chấm điểm, nhận flag
│   ├── front/src/components/Admin/    # UI quản trị BTC
│   ├── front/dist/                    # UI đã build, nginx phục vụ
│   ├── checkers/<lab>/                # Các checker chạy trong worker
│   └── collect_checker.py             # Chuyển checker request qua SSH
├── labs/<lab>/                        # Cấu hình lab và ứng dụng VM
│   ├── lab.json                       # Đội, IP, task, cổng dịch vụ
│   └── ...                            # Web lab, agent, provisioning
├── ops/<pool>/management-config       # SSH config vào pool VM
├── windows/                           # Cấu hình và SSH riêng của Windows
└── shared/labconfig.py                # Đọc lab.json, dựng lệnh SSH
```

## 2. Bật hệ thống

Lệnh gốc là `python khoi-dong/meko.py ...` trên Windows hoặc `./khoi-dong/meko.sh ...` trên Linux. Tệp `.bat`/`.sh` chuyển lệnh tới `meko.py`.

```text
meko.bat / meko.sh
  → khoi-dong/meko.py: main()
  → khoi-dong/cau_hinh.py: load()
      → chọn file cấu hình Linux/Windows theo hệ điều hành
      → đọc labs/<lab>/lab.json
      → xác định thư mục ForcAD và SSH config của hệ điều hành
```

### Bật ForcAD

```text
python khoi-dong/meko.py server
  → meko.py: server()
  → kiểm tra Docker
  → docker compose up -d
      → platform/ForcAD-demo/docker-compose.yml
          → postgres, redis, rabbitmq       (lưu trữ/hàng đợi)
          → initializer                     (nạp cấu hình ban đầu)
          → ticker, celery                  (tick và chạy checker)
          → client-api, admin-api, events   (API)
          → http-receiver                   (nhận flag)
          → nginx                           (dashboard/API :18080)
  → chờ postgres sẵn sàng
  → ticker: chạy /app/scripts/setup_round1.py (schema round)
```

Website đăng ký đội là tiến trình riêng: chạy `npm start` trong `platform/MekoDataCTF_Website/` để mở cổng 3000. ForcAD dashboard/API chạy qua nginx cổng 18080.

### Bật bộ cờ và collector

```text
python khoi-dong/meko.py flag
  → meko.py: flag()
  → docker compose up -d postgres redis rabbitmq celery ticker http-receiver
  → kiểm tra SSH qua thư mục pool của hệ điều hành tới host checker
  → meko.py: collector_start()
  → platform/ForcAD-demo/collect_checker.py --rpc-only --labs <LABS>
      → shared/labconfig.py đọc labs/<lab>/lab.json
      → chờ request trong platform/ForcAD-demo/checkers/<lab>/rpc/
```

Collector phải chạy trước round; nếu không checker hết hạn chờ và trả `110` (`SSH collector unavailable`).

### Mở round

```text
python khoi-dong/meko.py round start [lab]
  → meko.py: round_cmd()
  → platform/ForcAD-demo/switch_round.py --to <lab> --yes --stop --start
  → Admin API chuẩn bị round và bật trạng thái
  → backend/services/ticker/__main__.py: main()
  → backend/lib/storage/competition.py: pump()
      → schedule_puts() / put_flag() đặt flag lên dịch vụ đội
      → verify() kiểm tra dịch vụ, flag và SLA
      → cập nhật kết quả/điểm, kết thúc round theo lịch
```

Ticker chạy trong container. Nếu ticker khởi động lại, nó tự tắt trạng thái round; BTC kiểm tra rồi bật lại.

## 3. Ví dụ: nút “Thêm gateway trung gian”

Gateway là các SSH local forward từ máy BTC, qua host `checker` của pool, tới cổng dịch vụ của VM đội. Nút này không tạo VM/router mới.

```text
BTC mở Dashboard :18080
  → nginx phục vụ platform/ForcAD-demo/front/dist/
  → front/src/components/Admin/HostControl.vue
      → toggleGateway() → POST /admin/host/gateway/start/
  → admin-api/viewsets/__init__.py đăng ký route /host/<action>/
  → backend/services/admin/viewsets/host_bridge.py: host_action()
      → kiểm tra phiên admin, Origin, action
      → đọc backend/.host-bridge-token
      → POST host.docker.internal:18090/gateway/start
  → khoi-dong/host_bridge.py: Handler.do_POST()
      → ACTIONS['gateway/start'] → start_gateway()
      → khoi-dong/cau_hinh.py: load() và gateway_plan()
          → đọc LABS từ file cấu hình đã chọn
          → đọc labs/<lab>/lab.json: teams[].ip và service_ports
      → khoi-dong/meko.py: gateway_start()
          → sinh SSH -L cho từng đội × từng service_port
          → SSH -F <ops theo OS>/<pool>/management-config -N ... checker
          → ghi khoi-dong/logs/gateway.pid và gateway.log
```

Kết quả trả về UI qua bridge. `HostControl.vue` gọi `/admin/host/status/` định kỳ; bridge lấy `gateway_info()` để báo PID, trạng thái và danh sách cổng.

### Cổng gateway tính thế nào? (ví dụ Linux)

```text
khoi-dong/cau-hinh.conf
  → LABS=full_rounds,full_rounds/round2
  → POOL=pool141 → ops/pool141/management-config
  → GATEWAY_BIND= (trống: tự lấy IP LAN máy BTC)
       ↓
khoi-dong/cau_hinh.py: load()
       ↓
labs/full_rounds/lab.json + labs/full_rounds/round2/lab.json
  → gateway_plan(): mỗi service_port × mỗi team
       ↓
khoi-dong/meko.py: gateway_forwards()
  → -L <IP-bind>:<cổng-local>:<IP-VM>:<cổng-service>
       ↓
SSH qua host checker → mạng pool → VM đội
```

Cổng local bắt đầu từ `20001` và tăng dần. `GATEWAY_BIND=127.0.0.1` chỉ cho máy BTC truy cập. Để trống thì bind IP LAN; máy khác cần được firewall cho phép.

Ví dụ một nhánh:

```text
<IP-LAN-máy-BTC>:20001 → SSH checker → <IP-VM-đội>:<service_port>
```

### Dừng riêng gateway

```text
HostControl.vue: toggleGateway()
  → POST /admin/host/gateway/stop/
  → host_bridge.py (admin API) → khoi-dong/host_bridge.py
  → ACTIONS['gateway/stop'] → stop_gateway()
  → meko.py: gateway_stop()
      → đọc gateway.pid → dừng tiến trình SSH → xóa gateway.pid
```

Hoặc chạy `python khoi-dong/meko.py gateway stop`. Thao tác này chỉ đóng tunnel; không dừng Docker, collector hay round.

## 4. Luồng một lượt checker và nộp flag

```text
ticker → Celery worker → checkers/<lab>/<task>.py check|put|get <IP-đội>
  → checkers/<lab>/common.py: rpc()
      → ghi rpc/<id>.request.json, chờ response
  ⇅ thư mục checker được mount giữa Docker và máy chủ
collect_checker.py: process_rpc()
  → xác thực request/IP/task theo lab.json
  → shared/labconfig.py: ssh(...)
  → SSH tới checker VM → agent trên VM → HTTP tới service đội
  → kết quả 101/102/103/104/110
  → ghi rpc/<id>.response.json → checker trả kết quả cho ForcAD
  → competition.py ghi SLA/flag/điểm
```

Nộp flag từ Website:

```text
Website routes/scoreboard.js → PUT ForcAD /flags/
  → backend/services/http_receiver/views.py kiểm tra X-Team-Token
  → backend/lib/flags/judge.py → backend/lib/storage/attacks.py
  → ghi capture và điểm
```

Website gọi API qua nginx, không truy cập trực tiếp database ForcAD.

## 5. Tắt hệ thống

Nếu round đang chạy, dừng round trước; sau đó dừng tunnel, collector, Docker. Website Node dừng riêng bằng Ctrl+C.

```text
1. python khoi-dong/meko.py round stop
   → switch_round.py → Admin API → round_control/competition → ticker ngừng round
2. python khoi-dong/meko.py gateway stop
   → đóng SSH tunnel và cổng forward
3. python khoi-dong/meko.py collector stop
   → dừng collect_checker.py
4. python khoi-dong/meko.py stop-server
   → docker compose stop; dữ liệu database vẫn giữ
5. Terminal Website: Ctrl+C
   → dừng app.js/Node.js nếu đang chạy npm start
```

Chỉ dừng collector khi round còn chạy sẽ khiến checker mất đường tới VM và có thể chấm dịch vụ đội là lỗi. `stop-server` chỉ dừng Docker, không tự dừng bridge, gateway, collector hoặc website. Không xóa `docker_volumes/` nếu cần giữ dữ liệu.

## 6. Tra nhanh file theo thao tác

| Thao tác | Chuỗi file chính |
|---|---|
| Bật ForcAD | `meko.py` → `cau_hinh.py` → `docker-compose.yml` → `setup_round1.py` |
| Bật checker | `meko.py` → `collect_checker.py` → `shared/labconfig.py` → `labs/<lab>/lab.json` |
| Mở/dừng round | `meko.py` → `switch_round.py` → `backend/services/admin/viewsets/round_control.py` → `backend/lib/storage/competition.py` → ticker |
| Thêm/dừng gateway | `HostControl.vue` → `backend/services/admin/viewsets/host_bridge.py` → `khoi-dong/host_bridge.py` → `meko.py` → `cau_hinh.py` → ops theo OS + `labs/<lab>/lab.json` |
| Chạy checker | `ticker/Celery` → `checkers/<lab>/common.py` → RPC JSON → `collect_checker.py` → SSH agent |
| Nhận flag | `routes/scoreboard.js` → `http_receiver/views.py` → `lib/flags/judge.py` → storage |
| Tắt Docker | `meko.py: stop_server()` → `docker compose stop` |

Đọc tiếp: [hướng dẫn khởi động](HUONG-DAN-KHOI-DONG.md), [luồng file từ trình duyệt tới VM](LUONG-CAC-FILE.md), [CLI khởi động](../khoi-dong/README.md).


## 7. Chức năng của thí sinh trên Website

### Đăng ký, đăng nhập, đăng xuất

```text
Trình duyệt
  → platform/MekoDataCTF_Website/routes/auth.js
      → POST /register: authController.register()
          → kiểm tra email, họ tên, MSSV, mật khẩu và trạng thái mở đăng ký
          → models/User.js tạo tài khoản → SQLite
          → tạo session → chuyển tới /team
      → POST /login: authController.login()
          → models/User.js tìm tài khoản/so mật khẩu
          → tạo session → /team hoặc /admin tùy role
      → POST /logout: authController.logout()
          → hủy session → trang chủ
```

### Tạo đội, vào đội và quản lý thành viên

```text
/team
  → routes/team.js kiểm tra quyền (requireContestant / requireCaptain)
  → controllers/teamController.js
      ├── POST /create → kiểm tra hồ sơ, tên đội, đăng ký còn mở
      │    → models/Team.js + Member.js tạo đội/đội trưởng
      │    → services/forcadSync.js requestSync() đồng bộ token sang ForcAD
      ├── POST /join → tìm đội bằng token → kiểm tra số thành viên → thêm Member
      ├── POST /profile → models/User.js cập nhật họ tên/MSSV
      ├── POST / (đội trưởng) → sửa tên/trường/liên hệ → yêu cầu sync ForcAD
      ├── POST /members/:id/remove → đội trưởng xóa thành viên
      ├── POST /leave → thành viên rời đội
      └── POST /disband → đội trưởng giải tán đội
           ↓
      models/User.js / Team.js / Member.js / Setting.js
           ↓
      config/database.js → SQLite data/mekodata.db
```

Đội cũng có thể gửi writeup:

```text
POST /team/writeup
  → teamController.submitWriteup()
  → helpers/multipart.js đọc file upload
  → services/writeupService.js kiểm tra/lưu tệp và metadata
  → models/Writeup.js + SQLite
```

Xóa writeup của đội đi qua `POST /team/writeup/:id/delete`; controller xác nhận writeup thuộc đội trong session trước khi xóa.

## 8. Scoreboard: dữ liệu và cập nhật trực tiếp

```text
Trình duyệt mở GET /scoreboard
  → platform/MekoDataCTF_Website/routes/scoreboard.js
  → views/scoreboard.ejs dựng trang
  → public/js/scoreboard-ui.js + public/js/arena.js
      ├── scoreboard/stream (SSE): services/arenaService.js giữ kết nối và đẩy trạng thái
      └── scoreboard/data/{tick-status,teams,arena}: route đọc API ForcAD
           → GET /api/client/<endpoint>/ qua FORCAD_URL
           → platform/ForcAD-demo/backend/services/api/views.py
           → backend/lib/storage/* đọc điểm, đội, trạng thái checker/capture
           → Website lọc trường công khai → gửi về trình duyệt để vẽ
```

Nếu SSE không dùng được, frontend lấy `/scoreboard/state` làm dự phòng. Các endpoint dữ liệu Website là read-only; chúng không chuyển tiếp cookie hay API quản trị ForcAD.

## 9. BTC quản trị Website và đội

```text
BTC đăng nhập role admin
  → routes/auth.js → authController.login() → session role=admin
  → routes/admin.js: requireAdmin bảo vệ toàn bộ /admin
  → controllers/adminController.js
      ├── dashboard / contents → thống kê, sửa nội dung trang chủ
      ├── schedule → cấu hình mở đăng ký, hạn, số thành viên
      ├── teams / teams/:id → danh sách và chi tiết đội
      ├── teams/:id/delete → xóa đội
      ├── teams/:id/token → cấp token mới
      │    → services/forcadSync.js requestSync()
      ├── teams/:id/forcad → sửa tên ghép với đội ForcAD
      ├── export.csv / export.xlsx → xuất danh sách
      └── writeups → xem, tải, xuất ZIP, xóa writeup
           → models/* / services/writeupService.js → SQLite/file storage
```

`services/forcadSync.js` chạy khi website khởi động, theo chu kỳ cấu hình và sau khi thay đổi đội/token. Nó đăng nhập Admin API ForcAD, ghép tên đội rồi cập nhật token đội trên ForcAD.

## 10. BTC quản lý đội và task bên ForcAD

```text
Dashboard ForcAD (/admin hoặc các trang API admin)
  → nginx → backend/services/admin/app.py
  → backend/services/admin/viewsets/__init__.py đăng ký route
      ├── teams.py → TeamApi → backend/lib/storage/teams.py
      │    → liệt kê / tạo / sửa / xóa đội trong ForcAD
      ├── tasks.py → TaskApi → backend/lib/storage/tasks.py
      │    → liệt kê / tạo / sửa / xóa task/checker
      ├── teamtasks.py → bật/tắt task chấm cho đội
      ├── round_control.py → trạng thái, chuẩn bị, bắt đầu/dừng, archive/recreate
      └── host_bridge.py → trạng thái và thao tác máy chủ (gateway/collector)
```

Đây là dữ liệu trong ForcAD, riêng với tài khoản/đội ở Website. Đồng bộ token nối hai hệ thống với nhau; tên đội được ghép theo cấu hình/candidate của Website.

## 11. Vòng đời round và thao tác sau cuộc thi

```text
Dashboard: nút Chuẩn bị
  → front/public/round-control.js
  → POST /api/admin/round1/prepare/
  → backend/services/admin/viewsets/round_control.py: round1_prepare()
  → backend/lib/storage/competition.py: prepare(lab)
  → đọc backend/lib/storage/lab_profile.py để biết task/tick/cấu hình lab

Dashboard: nút Bắt đầu / Dừng
  → round-control.js → POST /api/admin/round-control/
  → viewsets/round_control.py: round_control_update()
  → backend/lib/storage/round_control.py: set_enabled()
  → ticker đọc trạng thái và gọi competition.pump()

Dashboard: nút Lưu/Archive
  → POST /api/admin/round1/archive/
  → viewsets/round_control.py: round1_archive()
  → competition.archive_competition() → lưu snapshot, trả archive_id

Dashboard: nút Tái tạo từ archive
  → POST /api/admin/round1/recreate/
  → viewsets/round_control.py: round1_recreate()
  → competition.recreate_from_archive() → khôi phục trạng thái sẵn sàng
```

Việc chuẩn bị, lưu archive hoặc tái tạo round đều kiểm tra điều kiện/trạng thái trong backend. Nút **Dừng** chỉ tắt vòng thi; nó không tắt các container hay website.

## 12. Triển khai lab lên VM và tái tạo môi trường

```text
labs/<lab>/lab.json + labs/<lab>/service/ + labs/<lab>/sandbox/
  ├── service/deploy.py --apply
  │    → đọc lab.json và shared/labconfig.py
  │    → SSH tới từng VM đội/checker qua management-config
  │    → cài web service, cấu hình và systemd service
  ├── service/recycle.py
  │    → xác minh archive/điều kiện round
  │    → gọi deploy.install(..., reset_storage=True) trên VM
  │    → kiểm tra agent/service → gọi ForcAD recreate API
  └── sandbox/provisioning/playbook.yml + topology.yml
       → CyberRange tạo topology/VM → Ansible cài ứng dụng và checker
```

`deploy.py --apply` thay đổi máy ảo thật trong pool; chỉ dùng khi cần cài/cập nhật lab, không phải bước bật hằng ngày. `topology.yml` và playbook là đầu vào của CyberRange/Ansible, không được gọi tự động bởi Docker Compose.

## 13. Bảng tìm chức năng theo file

| Bạn muốn hiểu chức năng | Bắt đầu đọc | File tiếp theo |
|---|---|---|
| Đăng ký/đăng nhập | `Website/routes/auth.js` | `controllers/authController.js` → `models/User.js` → SQLite |
| Tạo/vào/sửa/rời đội | `Website/routes/team.js` | `controllers/teamController.js` → `models/Team.js`, `Member.js` → `forcadSync.js` |
| Nộp writeup | `Website/routes/team.js` | `teamController.js` → `helpers/multipart.js` → `writeupService.js` → `Writeup.js` |
| Xem scoreboard | `Website/routes/scoreboard.js` | `arenaService.js` → ForcAD `services/api/views.py` → storage → frontend arena |
| Nộp flag | `Website/routes/scoreboard.js` | ForcAD `services/http_receiver/views.py` → `lib/flags/judge.py` → storage |
| Quản trị Website | `Website/routes/admin.js` | `controllers/adminController.js` → models/services → SQLite |
| Đồng bộ token | `Website/services/forcadSync.js` | ForcAD Admin API → `backend/services/admin/viewsets/teams.py` |
| Quản lý đội/task ForcAD | `backend/services/admin/viewsets/__init__.py` | `teams.py`, `tasks.py`, `teamtasks.py` → `backend/lib/storage/` |
| Chuẩn bị/bắt đầu/dừng/archive round | `front/public/round-control.js` | `viewsets/round_control.py` → `backend/lib/storage/competition.py` |
| Triển khai lab lên VM | `labs/<lab>/service/deploy.py` | `shared/labconfig.py` → SSH → VM/systemd |
| Xóa writeup đội | `Website/routes/team.js` | `teamController.deleteOwnWriteup()` → `writeupService.remove()` → SQLite/file storage |

