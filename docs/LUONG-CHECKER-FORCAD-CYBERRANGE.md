# Luồng checker: ForcAD gọi vào CyberRange và chấm (check/put/get)

Tài liệu đi theo đúng một yêu cầu chấm, từ `ticker` trong Docker ra tới web của đội trong sandbox CyberRange rồi quay về. Lab ví dụ: `full_rounds` (Web), đội `team2` IP `10.90.0.12`, lỗ `sqli`. Đối chiếu mã nguồn ngày 13/11/2026.

Viết tắt: `FAD/` = `platform/ForcAD-demo/`, `LAB/` = `labs/full_rounds/`.

## 0. Toàn cảnh một lệnh check

```text
[DOCKER: ticker]                                   (FAD/backend, mount ./backend:/app:ro)
competition.pump()  ── phase 'checking'/'running'/probe
  └─ competition.verify() / put_flag() / health_probe()
       └─ CheckerRunner.check|put|get()            FAD/backend/lib/helpers/checkers.py
            └─ subprocess:  python /checkers/full_rounds/sqli.py check 10.90.0.12
                 └─ sqli.py = bản chép _template/task.py
                     └─ forcad_rpc.main('sqli', root=/checkers/full_rounds/rpc)
                          FAD/checkers/_shared/forcad_rpc.py
                          ├─ GHI  /checkers/full_rounds/rpc/<uuid>.request.json
                          │        {id, expires, payload:{task,action,ip,key,locator,flag}}
                          └─ CHỜ  /checkers/full_rounds/rpc/<uuid>.response.json  (tối đa 40s)
                                   │   ↑ thư mục FAD/checkers/ được mount CHUNG host ↔ container
[HOST: collector]  (chạy NGOÀI Docker, trên máy BTC)        FAD/collect_checker.py  --rpc-only
  vòng lặp 0,5s quét rpc/*.request.json
  └─ process_rpc(request, lab)
       ├─ KIỂM id(32hex) + còn hạn + ip∈lab.json + task∈lab.json
       ├─ SSH  (labconfig.ssh): ssh -F ops/pool141/management-config checker "<agent_command>"
       │        stdin = payload JSON,  timeout = agent_timeout (35s)
       └─ GHI  <uuid>.response.json  {status, public, private}
                │   SSH: 10.32.8.175 → man(192.168.64.106) → checker(10.90.0.30)
[VM checker 10.90.0.30]                              (nguồn: LAB/checker/)
/opt/meko-checker/agent.py  ── đọc 1 request JSON qua stdin
  └─ forcad.execute(config, request)                forcad.py
       └─ meko_checker.run(task, action, team_url, …)  meko_checker.py
            └─ lớp lỗ: Sqli/Idor/Upload/Jwt/Backup .check|put|get()
                 └─ HTTP tới web đội  http://10.90.0.12/   (nguồn: LAB/app/app.py)
  └─ in {status, public, private} JSON ra stdout
```

Kết quả đi NGƯỢC lại y hệt: agent stdout → collector ghi `response.json` → `forcad_rpc` đọc → in `public` ra stdout, `private` ra stderr, **trả trạng thái bằng mã thoát** → `run_generic_command` bắt mã thoát → `CheckerVerdict` → `verify()/put_flag()`.

**Ba ranh giới quan trọng:**
1. ForcAD trong Docker **không** SSH ra ngoài; nó chỉ ghi/đọc file JSON trong `checkers/<lab>/rpc/`.
2. Thư mục đó **mount chung** giữa container `ticker`/`celery` và máy host → collector trên host đọc được.
3. Chỉ **collector trên host** mới SSH vào sandbox. VM checker **không** chủ động gọi ra ngoài.

---

## 1. Phía ForcAD (trong Docker) gọi checker

`competition.py` gọi `CheckerRunner` (FAD/backend/lib/helpers/checkers.py) cho 3 hành động. Lệnh dựng ra là một **tiến trình con** chạy tệp checker trong container:

| Hành động | Gọi ở pha | Lệnh dựng (argv) |
|---|---|---|
| `check` | `checking` (verify) + probe 30s | `python /checkers/full_rounds/<lỗ>.py check <ip>` |
| `put` | `running` (schedule_puts) | `python /checkers/full_rounds/<lỗ>.py put <ip> <private_flag_data> <flag> <vuln>` |
| `get` | `checking` (sau khi check UP) | `python /checkers/full_rounds/<lỗ>.py get <ip> <private_flag_data> <flag> <vuln>` |

- `_checker_command()`: với `full_rounds`/`full_rounds_crypto` chạy `[python, <path>]`; lab khác chạy `[<path>]` trực tiếp.
- `<private_flag_data>`: PUT truyền chuỗi JSON (seed/tick); sau PUT thành công, `task.set_flag_data` ghi lại bằng **locator** checker trả về (vd `{"u","p","id"}`) để GET dùng lại.
- Mã thoát của tiến trình = trạng thái ForcAD (`run_generic_command` đọc exit code).

Tệp `<lỗ>.py` (vd `sqli.py`) là **bản chép** của `FAD/checkers/_template/task.py`:

```python
HERE = Path(__file__).resolve()
from forcad_rpc import main          # FAD/checkers/_shared/forcad_rpc.py
raise SystemExit(main(HERE.stem, root=HERE.parent / 'rpc'))   # HERE.stem = 'sqli', root=.../full_rounds/rpc
```

Tức **tên tệp = tên lỗ**, **thư mục chứa = tên lab**. Thêm lỗ mới = chép mẫu, đổi tên.

---

## 2. Hộp thư RPC (file JSON) — nối Docker ↔ host

`forcad_rpc.py` (FAD/checkers/_shared/forcad_rpc.py):

**`main(task, root)`** đọc argv → dựng payload:
```text
check:  argv = [check, <ip>]                       → {task, action:'check', ip}
put/get: argv = [put|get, <ip>, <key>, <flag>, <vuln>]
         → {task, action, ip, key:argv[3], locator:argv[3], flag:argv[4]}
```

**`rpc(payload, timeout=40, root)`**:
1. Tạo `identity = uuid4().hex`.
2. Ghi nguyên tử `<identity>.request.json` = `{id, expires: now+40, payload}` (ghi `.tmp` rồi `os.replace`).
3. **Chờ** `<identity>.response.json` xuất hiện, kiểm tra 0,1s/lần, tối đa 40s.
4. Hết giờ → trả `{status:110, public:'SSH collector unavailable'}`.
5. Dù thành/bại đều **xóa** cả request lẫn response (dọn hộp thư).

`main` in `public` ra stdout, `private` ra stderr, **return `status`** (→ mã thoát).

---

## 3. Collector trên host đọc hộp thư và SSH vào sandbox

`FAD/collect_checker.py` chạy **trên máy BTC, ngoài Docker** (`meko.py flag` hoặc `collector start`), đọc cấu hình lab qua `shared/labconfig.py`.

**`process_rpc(path, lab)`** cho mỗi `*.request.json`:
1. Lấy `identity` từ tên tệp; nếu đã có `.response.json` thì bỏ qua (đã xử lý).
2. Kiểm: `identity` khớp 32 hex, `data['id']==identity`, `0 < expires-now ≤ 45`.
3. Kiểm **phạm vi**: `payload['ip'] ∈ lab.json teams` và `payload['task'] ∈ lab.json tasks` — chặn gọi ngoài danh sách.
4. SSH chạy agent trên VM checker:
   ```text
   labconfig.ssh(lab, lab['checker_host'], lab['agent_command'])
   = ssh -F ops/pool141/management-config -o BatchMode=yes -o ConnectTimeout=8 checker \
       "sudo -n /usr/bin/python3 /opt/meko-checker/agent.py --config /etc/meko-checker/config.json"
   stdin  = json.dumps(payload)
   timeout = lab['agent_timeout'] (35s)
   ```
5. Nhận stdout = JSON kết quả; kiểm `status ∈ {101,102,103,104,110}`.
6. Ghi nguyên tử `<identity>.response.json = {status, public, private, id}`.
7. Lỗi SSH / agent không chạy / timeout → `{status:110, public:'Sandbox agent unavailable'}`.

`agent_command`, `agent_timeout`, `checker_host`, `ssh_config`, `teams`, `tasks` đều lấy từ `LAB/lab.json`. Đường SSH đi qua `ops/pool141/management-config`: `10.32.8.175 → man → checker/team*`.

---

## 4. VM checker chạy agent và chấm thật

| Tệp nguồn (repo) | Cài tới (VM checker) | Vai trò |
|---|---|---|
| `LAB/checker/agent.py` | `/opt/meko-checker/agent.py` | Đọc 1 request JSON qua stdin, in kết quả JSON ra stdout |
| `LAB/checker/forcad.py` | `/opt/meko-checker/forcad.py` | `execute()`: tra URL đội theo IP, gọi `run()` |
| `LAB/checker/meko_checker.py` | `/opt/meko-checker/meko_checker.py` | Logic check/put/get chung + từng lỗ |
| cấu hình | `/etc/meko-checker/config.json` | Bảng `teams` (IP → url, team, staff_password), `timeout` |

**`agent.py`** → đọc stdin → `forcad.execute(config, request)`:
```python
team = config["teams"][request["ip"]]           # IP → {url, team, staff_password}
return meko_checker.run(request["task"], request["action"], team["url"],
                        team=team.get("team"), staff_password=...,
                        flag=request.get("flag"), private=request.get("locator"))
```

**`meko_checker.run(task, action, base, …)`** chọn lớp lỗ rồi gọi hành động; mọi bước là **HTTP tới web đội** (`http://10.90.0.12/`), đi qua chức năng bình thường của cửa hàng (không API riêng):

| Lỗ | `check` (kiểm chức năng → SLA) | `put` (cắm flag) | `get` (đọc lại flag) |
|---|---|---|---|
| sqli | đăng ký khách; tìm bộ sưu tập ra đúng/rỗng; lưu & đọc lại ghi chú | lưu flag làm `collection_notes.note`, đọc lại thấy flag | đăng nhập lại chủ, mở note theo id, phải thấy flag |
| idor | tạo đơn có memo, xem hóa đơn thấy memo, đơn có trong danh sách | đặt đơn với memo = flag | mở hóa đơn theo id, phải thấy flag |
| upload | tải manifest hợp lệ, preview chạy, đọc lại stylist_note; manifest rác bị 400 | tải bộ phối có `stylist_note` = flag | mở `/outfits/<token>`, phải thấy flag |
| jwt | staff tạo offer + cấp hạng; hội viên đọc được offer bằng token hợp lệ | offer `code` = flag, cấp hạng cho khách mới | mở `/member/offers/<id>`, phải thấy flag |
| backup | staff lưu đối soát; bản xuất `/exports/operations.sql` chứa đúng ref+value | đối soát `value` = flag | tải lại bản xuất (staff), phải thấy flag |

Kết thúc, mỗi hành động trả `{status, public, private}`:
- `check`/`get` thành công → `{101, 'OK', ''}`.
- `put` thành công → `{101, public=json(order_id/token/…), private=json(locator)}` ← `private` quay về ForcAD thành `flag.private_flag_data` để GET sau dùng.
- Sai chức năng → MUMBLE(103); flag mất/sai → CORRUPT(102); không kết nối được web đội → DOWN(104); lỗi cấu hình checker → 110.

> Checker **không** kiểm lỗ hổng còn hay đã vá — nó chỉ đi qua chức năng hợp lệ. Nhờ vậy đội vá đúng (không phá chức năng) vẫn được UP.

---

## 5. Hai cách ForcAD dùng "check"

| Nơi gọi | Hàm | Làm gì |
|---|---|---|
| Pha `checking` cuối tick | `competition.verify()` | chạy `check()`; nếu UP thì `get()` các flag tick gần đây; ghi `TeamTasks.status`, chấm `MekodataSLA` |
| Trong tick, mỗi `probe_seconds` (30s) | `competition.run_health_probes()` | chỉ chạy `check()` (KHÔNG get flag); 1 lần DOWN trong tick ⇒ mất toàn bộ SLA tick đó, và bảng hiển thị DOWN tới hết tick |
| Pha `running` | `competition.put_flag()` | `put()` cắm flag; chỉ khi UP mới `storage.flags.add_flag` (sinh flag điểm) |

Mã trạng thái: **101** UP · **102** CORRUPT · **103** MUMBLE · **104** DOWN · **110** lỗi checker/collector/agent (transport).

---

## 6. Điểm hỏng thường gặp (lần theo mã 110)

| Triệu chứng | Nghĩa | Xem |
|---|---|---|
| `110 SSH collector unavailable` | `forcad_rpc` chờ 40s không có response → **collector chưa chạy** (hoặc sai `MEKO_LAB`) | `meko.py collector status`; bật `meko.py flag` |
| `110 Sandbox agent unavailable` | collector SSH tới checker lỗi/timeout, hoặc agent trên VM lỗi | `ops/pool141/management-config`, `meko.py status` (SSH máy chấm), log `khoi-dong/logs/` |
| `104 DOWN` (Service unreachable) | agent chạy được nhưng web đội không phản hồi | web đội `10.90.0.1x:80`, Apache/Flask trên VM đội |
| `103 MUMBLE` | web đội phản hồi nhưng chức năng sai (đội vá hỏng) | so với `meko_checker` bước tương ứng |
| `110 Checker configuration invalid` | thiếu `staff_password` cho lỗ jwt/backup | `/etc/meko-checker/config.json` trên VM |

## 7. Cấu hình liên quan

| Tệp | Quyết định |
|---|---|
| `LAB/lab.json` | `teams` (IP), `tasks`, `checker_host`, `agent_command`, `agent_timeout`, `ssh_config` |
| `ops/pool141/management-config` | alias SSH `checker`, `team1..3`, ProxyJump qua pool |
| `FAD/backend/lib/storage/lab_profile.py` | `prefix` = thư mục checker, danh sách `tasks`, `probe_seconds`, số tick |
| Biến `MEKO_LAB` / `--labs` | collector phục vụ (các) lab nào |
| `/etc/meko-checker/config.json` (VM) | URL + staff_password từng đội, timeout |

---

**Luồng Crypto (round 2) giống hệt**, chỉ khác: thư mục `checkers/full_rounds_crypto/`, agent `/opt/crypto-checker/agent.py` (khai trong `LAB/round2/lab.json`), và web đội thay bằng 3 dịch vụ TCP line-JSON cổng 9011–9013 (`LAB/round2/crypto_ad/service.py`).
