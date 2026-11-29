# Báo cáo thay đổi mã nguồn và kiểm tra khởi động Linux

**Ngày kiểm tra:** 17/11/2026  
**Mốc so sánh Git:** `df4be0e` (`HEAD`)  
**Workspace:** `MekoDataCTF_dat`

## Phạm vi báo cáo

Workspace đã có nhiều file thay đổi trước khi kiểm tra trong lượt này. Báo cáo ghi lại các thay đổi mã nguồn và cấu hình đang có so với `HEAD`; nó không khẳng định tất cả thay đổi trước đó do lượt làm việc này tạo ra. Danh sách file đầy đủ nằm ở phụ lục.

Khi so sánh bỏ qua CRLF, có **63 file mã nguồn/cấu hình đã theo dõi** có nội dung thay đổi và **38 file mới/chưa theo dõi** trong các cây mã nguồn chính. Git hiển thị khoảng **352 file source-like** bị sửa nếu tính cả thay đổi xuống dòng; nhiều file trong số đó chỉ đổi LF/CRLF. Phụ lục có cả bundle đã build trong `front/dist`.

## 1. Khởi động trên Linux

Windows đang dùng `KHOI-DONG-LAI-MEKO.bat` ở thư mục gốc. Linux trước đây chỉ có CLI tổng quát ở `khoi-dong/meko.sh`, không có script tương ứng ở thư mục gốc để dựng Docker và bật collector cho Meko Boutique.

Đã thêm `KHOI-DONG-LAI-MEKO.sh` tại cùng vị trí với file Windows. Script:

1. Tìm thư mục project theo vị trí của chính nó, kiểm tra Docker/Python và cấu hình Compose.
2. Dùng Compose project riêng `mekodatctf-dat` để tránh dùng chung container với checkout khác; chặn nếu checkout khác đang giữ cổng 18080.
3. Chạy `docker compose up -d --build`.
4. Chờ PostgreSQL tối đa 60 giây và chờ initializer tạo bảng `GameConfig` (tối đa 180 giây) trước khi cài schema lượt.
5. Chạy `setup_round1.py`, bật collector tách phiên nền với `MEKO_LAB=meko_boutique`, ghi log vào `khoi-dong/logs/` và mở trang quản trị nếu có desktop.
6. Nếu có lỗi sau khi bật Compose, dừng các container vừa khởi động nhưng giữ nguyên dữ liệu.

Launcher ở thư mục gốc cố ý chạy Meko Boutique như file `.bat`. CLI `khoi-dong/meko.sh` đọc `khoi-dong/cau-hinh.conf`, hiện đang đặt `LABS=full_rounds,full_rounds/round2`; hai cách chạy vì vậy nhắm tới cấu hình lab khác nhau.

### Kết quả chạy thử khởi động

- `bash -n KHOI-DONG-LAI-MEKO.sh`: đạt.
- `python3 khoi-dong/meko.py --help`: chạy được.
- `docker compose ... config --quiet`: cấu hình Compose hợp lệ (Docker chỉ cảnh báo trường `version` cũ không còn dùng).
- Lần chạy đầu trên database cũ thất bại: PostgreSQL báo `invalid primary checkpoint record` và `could not locate a valid checkpoint record`.
- Theo chỉ dẫn tạo database mới, dữ liệu PostgreSQL lỗi được giữ nguyên tại `platform/ForcAD-demo/docker_volumes/postgres/data.corrupt-20261117-1926`; một thư mục `data` mới được khởi tạo cho lần chạy hiện tại. Không dùng `docker compose down -v` và không xóa thư mục dữ liệu cũ.
- Lần khởi tạo database mới đầu tiên phát hiện thứ tự race: PostgreSQL sẵn sàng trước khi initializer tạo schema nền. Đã bổ sung cho launcher chờ `GameConfig` có dữ liệu trước khi chạy `setup_round1.py`.
- Stack Compose dùng chung trước đó còn tái sử dụng Redis/RabbitMQ mang nhãn checkout anh em. Đã dừng project cũ `forcad-demo` (không xóa container hay volume), rồi chạy lại dưới project riêng `mekodatctf-dat`; toàn bộ container của stack mới trỏ tới checkout này.
- Chạy lại `./KHOI-DONG-LAI-MEKO.sh`: build thành công, initializer kết thúc mã 0, `GameConfig` có 2 bản ghi, schema Round 1 được cài và collector chạy độc lập (PID 38102 còn sống sau khi launcher kết thúc). Các container dịch vụ đang chạy; container `initializer` đã thoát mã 0 như thiết kế.
- Kiểm tra HTTP trên `http://127.0.0.1:18080`: `/`, `/admin/`, `/admin/login/`, bundle JavaScript giao diện, `/api/admin/health/` và `/api/client/tick-status/` đều trả 200. `/api/admin/login/` trả 405 với GET vì endpoint chỉ nhận POST; `/api/admin/round-control/` trả 403 khi chưa có phiên đăng nhập. Điều này xác nhận backend admin hoạt động và endpoint được bảo vệ, nhưng chưa xác nhận đăng nhập hay nội dung bảng điều khiển sau đăng nhập vì chưa có thông tin đăng nhập.

Launcher kiểm tra cổng 18080 và dùng tên Compose project riêng để không thay thế container của checkout anh em đang chạy.

## 2. Thay đổi chức năng trong source hiện có

### ForcAD: thời gian vòng và điều khiển vòng thi

- Bổ sung cấu hình thời gian cho mỗi lượt: giây mỗi tick, tổng số phút và thời gian dành cho checker. Giá trị được kiểm tra kiểu số, giới hạn lưu trữ, tổng thời gian phải chia hết cho tick và phải còn ít nhất 60 giây cho lượt tấn công trước khi chấm.
- Cho phép lưu/cập nhật thời gian trong trạng thái vòng thi; chỉ cho phép khi vòng sẵn sàng hoặc lượt trước đã lưu hồ sơ. Trạng thái được đưa ra API quản trị và API trạng thái cho giao diện.
- Tính lại tick offset/số tick theo cấu hình lưu, và đưa thời gian đã cấu hình vào bản snapshot của lượt thi.
- Thời gian xem trước trong profile đang đặt **60 giây** để thử, thay vì 600 giây. `switch_round.py` cũng đổi thông báo tương ứng từ 10 phút sang 1 phút. Cần đổi lại cấu hình này trước khi tổ chức lượt thi thật nếu mục tiêu là 10 phút.

### ForcAD: điểm và nhật ký chiến trường

- Tách chuẩn hóa điểm ra `backend/lib/storage/scoring.py`: tính attack/defense theo thang điểm RuCTFE 2012, giữ điểm thô cùng điểm đã chuẩn hóa, xếp hạng đội và tính snapshot bảng điểm.
- Sửa ranh giới tuổi flag để vòng đời N tick bao gồm đúng N tick kể từ lúc sinh; TTL trong Redis cũng đổi từ gấp đôi về đúng thời gian flag còn hiệu lực.
- Bổ sung `backend/lib/storage/battle_log.py` và schema sự kiện: ghi cấu hình slot/thời gian, bắt đầu/chuyển trạng thái cuộc thi, đặt flag, CHECK/PUT/GET, kết quả checker, health probe và các lần nộp flag được xử lý.
- Đưa bảng sự kiện/audit vào lưu trữ và snapshot archive; report JSON có thể tải từ API quản trị sau khi vòng kết thúc hoặc đã lưu hồ sơ. Có CLI `khoi-dong/export_battle_log.py` để xuất báo cáo ra `artifacts/battle-logs/`.
- Bộ xuất báo cáo loại token, giá trị flag và seed; thời gian submit không được coi là thời điểm khai thác thực tế.

### Website: báo cáo sự cố

- Thêm luồng incident cho đội và quản trị viên: tạo/xem danh sách/chi tiết, trao đổi bình luận, ghi chú nội bộ quản trị, đổi trạng thái/mức ưu tiên/người phụ trách, đóng báo cáo và thống kê.
- Đính kèm tối đa 5 bằng chứng mỗi lần, giới hạn 2 MB/file; kiểm tra định dạng theo nội dung PNG/JPEG/PDF/UTF‑8 thay vì chỉ dựa vào tên file. Tải/xem ảnh dùng tiêu đề chống sniff và không cache.
- Lưu lịch sử sự kiện, tệp, bản chụp trạng thái cuộc thi; kiểm tra quyền theo đội/role trước khi đọc hoặc tải nội dung.
- Thêm model, service, controller, middleware upload, route, trang EJS, CSS/JS và nhãn tiếng Việt/Anh. Có các kiểm tra dành cho incident và xem trước giao diện trong thư mục `tests` (chưa chạy trong lượt kiểm tra này).
- Cải thiện bộ đọc multipart để tìm ranh giới file trong dữ liệu nhị phân và trả lỗi thân request không đầy đủ mà không đóng socket đột ngột.

### Website: tên đội và thời điểm mở bảng điểm

- Chuẩn hóa tên đội Unicode (NFKC, bỏ ký tự vô hình, gộp khoảng trắng) và so trùng theo khóa không phân biệt hoa thường; trigger SQLite giữ quy tắc này cho cơ sở dữ liệu hiện có.
- Ẩn bảng điểm và các API/submit liên quan cho đến 24 giờ trước giờ thi; hiển thị trang chờ có thời gian mở theo múi giờ Việt Nam. Quản trị viên vẫn xem được.
- Thay đổi hiển thị nhãn điểm thô/điểm chuẩn hóa trên bảng điểm và gỡ phần FAQ khỏi trang chủ.
- Chuyển link đổi ngôn ngữ thành query-only để giữ nguyên đường dẫn khi đang ở router con.

### Lab và CLI

- `labs/full_rounds/app/app.py` tách bản ghi ghi chú nội bộ khỏi view dùng cho SQLi có chủ đích: checker vẫn đọc được note cần thiết nhưng kết quả truy vấn công khai không làm lộ marker checker hoặc flag cũ.
- `shared/labconfig.py`, `khoi-dong/meko.py` và `host_bridge.py` chuyển đường dẫn SSH config nằm trong workspace sang đường dẫn tương đối khi gọi SSH từ thư mục gốc, đồng thời kiểm tra return code để báo SSH thành công chính xác hơn.
- Phụ lục liệt kê các thay đổi còn lại ở checker, storage, route và bundle giao diện theo từng file để tiện lần theo.
- `labs/full_rounds/training-definition.json` và `labs/meko_boutique/tests/test_round_schedule.py` cũng thay đổi cùng cấu hình/thời gian của các lượt thử.

## 3. Tệp khởi động Linux mới

| Tệp | Thay đổi |
|---|---|
| `KHOI-DONG-LAI-MEKO.sh` | Script Linux tương đương launcher Windows ở thư mục gốc; có Compose project riêng, kiểm tra cổng Docker, chờ PostgreSQL và initializer, cài schema, bật collector tách phiên nền và dọn container khi khởi động lỗi. |
| `docs/BAO-CAO-THAY-DOI-SOURCE-CODE.md` | Báo cáo kết quả khởi động và kiểm kê source/config đang thay đổi so với `HEAD`. |

## 4. Phụ lục: file mã nguồn/cấu hình

Danh sách bên dưới được tạo từ trạng thái Git tại thời điểm lập báo cáo. File trong `front/dist` là bundle đã build; file trong `tests` là mã kiểm tra, không có nghĩa là đã chạy.

### 4.1. Đã theo dõi và có thay đổi nội dung (bỏ qua CRLF)

- `khoi-dong/host_bridge.py`
- `khoi-dong/meko.py`
- `labs/full_rounds/app/app.py`
- `labs/full_rounds/training-definition.json`
- `labs/meko_boutique/tests/test_round_schedule.py`
- `platform/ForcAD-demo/backend/lib/storage/attacks.py`
- `platform/ForcAD-demo/backend/lib/storage/caching.py`
- `platform/ForcAD-demo/backend/lib/storage/competition.py`
- `platform/ForcAD-demo/backend/lib/storage/flags.py`
- `platform/ForcAD-demo/backend/lib/storage/lab_profile.py`
- `platform/ForcAD-demo/backend/lib/storage/round_control.py`
- `platform/ForcAD-demo/backend/lib/storage/round_schedule.py`
- `platform/ForcAD-demo/backend/scripts/create_tables.sql`
- `platform/ForcAD-demo/backend/services/admin/viewsets/__init__.py`
- `platform/ForcAD-demo/backend/services/admin/viewsets/round_control.py`
- `platform/ForcAD-demo/backend/services/api/views.py`
- `platform/ForcAD-demo/backend/services/http_receiver/views.py`
- `platform/ForcAD-demo/front/dist/arena.js`
- `platform/ForcAD-demo/front/dist/assets/AdminLogin.acf8cddb.css`
- `platform/ForcAD-demo/front/dist/assets/AdminLogin.cf4bc050.js`
- `platform/ForcAD-demo/front/dist/assets/AdminScoreboard.a5c8776b.css`
- `platform/ForcAD-demo/front/dist/assets/AdminScoreboard.bafd8ee7.js`
- `platform/ForcAD-demo/front/dist/assets/AdminTeamTaskLog.13b7a151.js`
- `platform/ForcAD-demo/front/dist/assets/ErrorBox.9c9d13f8.js`
- `platform/ForcAD-demo/front/dist/assets/FormWrapper.9dd76380.js`
- `platform/ForcAD-demo/front/dist/assets/LiveScoreboard.4d314ed5.js`
- `platform/ForcAD-demo/front/dist/assets/ScoreTable.084f58db.js`
- `platform/ForcAD-demo/front/dist/assets/Scoreboard.8b2d803e.js`
- `platform/ForcAD-demo/front/dist/assets/Statuses.5923f8f6.js`
- `platform/ForcAD-demo/front/dist/assets/TaskAdmin.934a7385.js`
- `platform/ForcAD-demo/front/dist/assets/TeamAdmin.a24c7102.js`
- `platform/ForcAD-demo/front/dist/assets/TeamScoreboard.3759fa32.js`
- `platform/ForcAD-demo/front/dist/assets/colors.126af2c0.js`
- `platform/ForcAD-demo/front/dist/assets/index.1949d9ca.js`
- `platform/ForcAD-demo/front/dist/index.html`
- `platform/ForcAD-demo/front/dist/round-control.js`
- `platform/ForcAD-demo/front/dist/tick-display.js`
- `platform/ForcAD-demo/front/index.html`
- `platform/ForcAD-demo/front/public/arena.js`
- `platform/ForcAD-demo/front/public/round-control.js`
- `platform/ForcAD-demo/front/public/tick-display.js`
- `platform/ForcAD-demo/switch_round.py`
- `platform/MekoDataCTF_Website/app.js`
- `platform/MekoDataCTF_Website/config/database.js`
- `platform/MekoDataCTF_Website/config/schema.sql`
- `platform/MekoDataCTF_Website/controllers/teamController.js`
- `platform/MekoDataCTF_Website/helpers/multipart.js`
- `platform/MekoDataCTF_Website/locales/en.json`
- `platform/MekoDataCTF_Website/locales/vi.json`
- `platform/MekoDataCTF_Website/middlewares/locals.js`
- `platform/MekoDataCTF_Website/models/Team.js`
- `platform/MekoDataCTF_Website/public/js/arena.js`
- `platform/MekoDataCTF_Website/routes/admin.js`
- `platform/MekoDataCTF_Website/routes/scoreboard.js`
- `platform/MekoDataCTF_Website/routes/team.js`
- `platform/MekoDataCTF_Website/services/arenaService.js`
- `platform/MekoDataCTF_Website/views/home.ejs`
- `platform/MekoDataCTF_Website/views/layouts/admin.ejs`
- `platform/MekoDataCTF_Website/views/layouts/main.ejs`
- `platform/MekoDataCTF_Website/views/partials/navbar.ejs`
- `platform/MekoDataCTF_Website/views/scoreboard.ejs`
- `platform/MekoDataCTF_Website/views/team/show.ejs`
- `shared/labconfig.py`

### 4.2. File source/config mới hoặc chưa theo dõi

- `KHOI-DONG-LAI-MEKO.sh`
- `khoi-dong/export_battle_log.py`
- `platform/ForcAD-demo/backend/lib/storage/battle_log.py`
- `platform/ForcAD-demo/backend/lib/storage/scoring.py`
- `platform/ForcAD-demo/backend/tests/test_battle_log.py`
- `platform/ForcAD-demo/front/dist/assets/AdminLogin.8374d1e3.css`
- `platform/ForcAD-demo/front/dist/assets/AdminLogin.d27669b4.js`
- `platform/ForcAD-demo/front/dist/assets/AdminScoreboard.a4048eb7.js`
- `platform/ForcAD-demo/front/dist/assets/AdminScoreboard.ab46cfd8.css`
- `platform/ForcAD-demo/front/dist/assets/AdminTeamTaskLog.38c8e37b.js`
- `platform/ForcAD-demo/front/dist/assets/ErrorBox.3ed56e1c.js`
- `platform/ForcAD-demo/front/dist/assets/FormWrapper.db6bfb05.js`
- `platform/ForcAD-demo/front/dist/assets/LiveScoreboard.1919ea6d.js`
- `platform/ForcAD-demo/front/dist/assets/ScoreTable.c2a14203.js`
- `platform/ForcAD-demo/front/dist/assets/Scoreboard.79bba3b7.js`
- `platform/ForcAD-demo/front/dist/assets/Statuses.cc9515b2.js`
- `platform/ForcAD-demo/front/dist/assets/TaskAdmin.6d744c27.js`
- `platform/ForcAD-demo/front/dist/assets/TeamAdmin.aca73d46.js`
- `platform/ForcAD-demo/front/dist/assets/TeamScoreboard.25a82d94.js`
- `platform/ForcAD-demo/front/dist/assets/colors.629a7c0b.js`
- `platform/ForcAD-demo/front/dist/assets/index.365e92bc.js`
- `platform/MekoDataCTF_Website/config/teamNameRules.js`
- `platform/MekoDataCTF_Website/controllers/incidentController.js`
- `platform/MekoDataCTF_Website/helpers/incidentLabels.js`
- `platform/MekoDataCTF_Website/helpers/teamName.js`
- `platform/MekoDataCTF_Website/middlewares/incidentForm.js`
- `platform/MekoDataCTF_Website/models/Incident.js`
- `platform/MekoDataCTF_Website/public/css/incidents.css`
- `platform/MekoDataCTF_Website/public/js/incidents.js`
- `platform/MekoDataCTF_Website/services/incidentService.js`
- `platform/MekoDataCTF_Website/tests/incidents.test.js`
- `platform/MekoDataCTF_Website/tests/previewIncidents.js`
- `platform/MekoDataCTF_Website/tests/teamName.test.js`
- `platform/MekoDataCTF_Website/views/incidents/detail.ejs`
- `platform/MekoDataCTF_Website/views/incidents/evidencePicker.ejs`
- `platform/MekoDataCTF_Website/views/incidents/list.ejs`
- `platform/MekoDataCTF_Website/views/incidents/new.ejs`
- `platform/MekoDataCTF_Website/views/scoreboard-waiting.ejs`
