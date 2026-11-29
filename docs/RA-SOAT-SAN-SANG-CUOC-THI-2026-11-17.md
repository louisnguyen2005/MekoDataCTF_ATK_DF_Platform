# Rà soát sẵn sàng cuộc thi — 17/11/2026

**Phạm vi đã chốt: 2 round, 3 đội; Full Rounds Web + Full Rounds Crypto, pool141.**

Kết luận: **chưa đủ điều kiện mở thi thật tại thời điểm kiểm tra**. Đánh giá kỹ thuật
58/100, dùng để ưu tiên công việc, không phải chứng nhận. Docker/ForcAD đã chạy,
nhưng đường tới checker đang timeout, collector dừng và roster website chưa đủ.
Không bắt đầu, reset, đổi cấu hình cuộc thi hay provision VM trong lần rà soát này.

## 1. Trạng thái kiểm chứng thực tế

| Hạng mục | Kết quả | Ý nghĩa |
|---|---|---|
| ForcAD | 11 service Up; initializer Exited (0) | Lớp server đã chạy. |
| Trạng thái thi | configured=true, ready, tick=0, enabled=false | Chưa mở thi; trạng thái phù hợp để chuẩn bị. |
| Hai slot | slot 1 full_rounds; slot 2 full_rounds_crypto ready | Đã có cấu hình hai vòng. Task crypto inactive khi vòng Web được chọn là bình thường. |
| Đội ForcAD | team1/2/3, IP 10.90.0.11–13, active | Đủ 3 đội; 2 đội mẫu đã inactive. |
| Task | Web: IDOR, SQLI, UPLOAD, JWT, BACKUP; Crypto: CURVEBALL, PADDING_ORACLE, ECDSA_NONCE | Đã đăng ký đủ 5+3 task. |
| Timing | timing=NULL; mặc định tick 300s, 10 tick/vòng, checker 60s, preview 60s | Mỗi vòng 50 phút + 1 phút xem đề; cần BTC chốt trước thi. |
| SSH checker | timeout tới hop 10.32.8.175:22 | Chưa chứng minh được kết nối tới agent/VM. |
| Collector | Không có collect_checker.py chạy | Chưa có cầu nối thực hiện CHECK/PUT/GET trên VM. |
| Gateway | Dừng | Chỉ bắt buộc nếu đội không có đường mạng trực tiếp tới VM. |
| Bridge | Cổng 18090 hoạt động, báo đúng hai lab/pool141 nhưng SSH fail | Tiến trình được bật từ bản source cũ, cần thống nhất thư mục. |
| SQLite website trong workspace | 3 user, 1 đội, 1 member; team1 khớp token ForcAD | Còn thiếu đăng ký/ghép đội website team2 và team3. Không xuất token ra báo cáo. |
| Website | / và /login HTTP 200; /scoreboard và /scoreboard/state HTTP 403 với khách | 403 phù hợp lịch mở scoreboard, không kết luận đây là lỗi server. |
| Lịch website | Thi 06/12/2026 08:00–17:00; hạn đăng ký 01/12/2026 23:59, UTC+7 | Scoreboard khách mở trước thi 1 ngày: 05/12 08:00. Cần lịch diễn tập riêng. |

SQLite trên được mở read-only từ workspace hiện tại. Tiến trình website chỉ hiện
`node app.js`, chưa xác định được working directory từ dòng lệnh đó; phải đối chiếu
đường dẫn triển khai trước khi coi các số đếm này là roster của đúng tiến trình.

Bản chụp đã loại bí mật: [snapshot.json](../artifacts/contest-readiness-2026-11-17/snapshot.json).
Script kiểm tra lại: [snapshot.py](../artifacts/contest-readiness-2026-11-17/snapshot.py).
Snapshot kiểm tra tên trực tiếp/tên mapping; không thay thế toàn bộ thuật toán slug của forcadSync.

## 2. Những việc bắt buộc trước khi mở thi

| Ưu tiên | Thiếu gì / bằng chứng | Việc cần làm và tiêu chí đạt |
|---|---|---|
| P0 | SSH timeout, collector dừng | Bật đúng sandbox/VPN/tuyến tới pool141; SSH không tương tác tới checker thành công. Chạy đúng một collector phục vụ `full_rounds,full_rounds/round2`; xác nhận agent trả lời. Sau đó nghiệm thu CHECK/PUT/GET cho 3 đội × 8 task trong môi trường diễn tập. |
| P0 | SQLite workspace mới có team1; ForcAD có 3 đội | Hoàn tất 3 đội và thành viên; ghép tên website ↔ ForcAD ↔ IP VM một-một. Cả 3 token phải khớp, không trùng; thử đăng nhập và nộp cờ bằng tài khoản từng đội. Khóa đăng ký/roster khi chốt danh sách. |
| P0 | Có nhiều bản source cùng tham gia vận hành | Bridge PID được quan sát là 23668, chạy từ `C:\Users\Admin\Desktop\MekoData_Ky\atk_def_platform\khoi-dong\host_bridge.py`, khác workspace `MekoDataCTF_dat`. Cập nhật mục tự khởi động/bridge và xác nhận website, collector, mount Docker cùng dùng một bản source. Nghiệm thu nút web tác động đúng tiến trình và đúng log. |
| P1 | Nút bắt đầu không có kiểm tra sẵn sàng toàn chuỗi | `competition.py:316` start_slot kiểm trạng thái DB nhưng không kiểm SSH, collector, agent và đường nộp cờ trước khi bật gate tại dòng 333. Bổ sung preflight có lý do lỗi, kiểm tra độ mới heartbeat và lab của collector. Không cho mở nếu thiếu điều kiện bắt buộc. |
| P1 | Nút khởi động gốc còn chọn sai lab | `KHOI-DONG-LAI-MEKO.bat:7,58` cố định `meko_boutique`, không dùng danh sách hai lab hiện tại. Chuẩn hóa vào `cau-hinh.conf`/meko.py; kiểm tra chạy từ đường dẫn có khoảng trắng và từ working directory khác. CLI còn lỗi Unicode trên console cp1252; `python -X utf8` chạy được. |
| P1 | Chưa có biên bản diễn tập xuyên suốt | Chạy một cuộc diễn tập riêng từ tài khoản đội → website → receiver → điểm → chuyển round → archive/export. Đạt các ca đúng/sai/trùng/cờ mình/hết hạn, pause/resume, mất collector và khôi phục; không cộng điểm trùng hoặc quy lỗi hạ tầng thành lỗi đội. |
| P1 | Chưa có phục hồi dữ liệu đã nghiệm thu | Chưa tìm thấy quy trình/script sao lưu phối hợp và biên bản restore trong các thư mục vận hành đã kiểm tra. Sao lưu PostgreSQL + SQLite bằng backup API/nhất quán WAL + tệp write-up + cấu hình/bí mật riêng, lưu ngoài máy thi. Phục hồi vào môi trường khác và đối chiếu roster, điểm, hồ sơ, tệp tải về. JSON archive không thay thế toàn bộ backup. |
| P1 | Chưa tái lập được cài sạch | `writeupService.js:6` require archiver, package.json không khai báo; `npm ls archiver --depth=0` không có dependency trực tiếp. Thêm dependency trực tiếp và lockfile phù hợp, nghiệm thu `npm ci` ở môi trường riêng. Không gỡ/cài lại node_modules đang phục vụ cuộc thi chỉ để thử. |

## 3. Chức năng đã có và phần cần hoàn thiện

| Quy trình | Đã có | Còn cần nghiệm thu / bổ sung |
|---|---|---|
| Đăng ký, tạo/vào đội | Tài khoản cá nhân, giới hạn thành viên, chặn trùng tên, khóa đăng ký, giới hạn thử mã vào đội | Hoàn thiện roster 3 đội; chưa thấy giới hạn thử login/register ở route/controller đã đọc. Tách mã mời đội khỏi token nộp cờ để có thể thu hồi độc lập. |
| Đồng bộ đội/token | Sync tự động định kỳ, phát hiện unmatched/trùng mapping/token | Đang ghép theo tên/slug, chưa có liên kết ID bất biến website_team_id ↔ forcad_team_id ↔ VM. Cần kiểm lại sau đổi tên, đổi token và khởi tạo lượt mới. |
| Bắt đầu/dừng/chuyển round | Hai slot, pause/resume, lifecycle lock, giới hạn chuyển theo trạng thái | Preflight xuyên chuỗi, lịch chính thức, quy trình xử lý checker chưa xong và quyền quyết định dừng thi. |
| Nộp cờ/chấm điểm | Token lấy từ phiên đăng nhập; receiver, chống trùng và bảng điểm; nginx giới hạn /flags 2 request/s/token | Chứng minh toàn luồng từ cả 3 tài khoản; công bố thể lệ khớp công thức hiện tại: attack/defense chuẩn hóa, first blood, SLA, hòa điểm. Không suy điểm từ tổng attack_raw+defense_raw nếu bảng xếp hạng dùng chuẩn hóa. |
| Mạng và quyền đội | Lab mô tả IP/cổng, có SSH gateway tùy chọn | Kiểm tra từ máy thí sinh: web 80; crypto 9011/9012/9013; SSH vá dịch vụ. Xác minh không chạm được management/checker/secret của BTC. Đánh giá IPv4/IPv6 và đường Internet theo thể lệ; chưa kiểm thực tế do SSH đang fail. |
| Sự cố/khiếu nại | Báo sự cố, đính kèm, lịch sử, phân quyền đội/BTC, ghi chú nội bộ, xuất JSON | Phân người trực, mức ưu tiên và hạn phản hồi; cách bù thời gian/điểm phải có trong thể lệ. Không mặc định có cơ chế bù điểm tự động. |
| Write-up | Upload/download/xuất ZIP, giới hạn loại tệp, dung lượng và quyền đội | Bảng writeups chưa gắn competition_id/round; controller/save chưa có hạn nộp/freeze theo lượt. Cần chốt hạn, phiên bản cuối, liên kết lượt thi; ưu tiên trước khi dùng write-up để xét giải. |
| Kết thúc và công bố | Archive cả hai vòng, xuất battle log loại token/flag; có replay/reset | Có xuất roster CSV/XLSX và write-up ZIP; chưa thấy gói kết quả chính thức tổng hợp xếp hạng + điểm thành phần + SLA + roster + sự cố + write-up + phiên bản lab. Bổ sung biên bản BTC chốt kết quả và bản chia sẻ loại thông tin cá nhân/bí mật. |

## 4. Lỗi và rủi ro kỹ thuật xác nhận thêm

1. **CSRF Unicode gây ngoại lệ thay vì từ chối bình thường.**
   `middlewares/csrf.js:14` so độ dài chuỗi trước khi gọi timingSafeEqual trên Buffer.
   Chuỗi 48 ký tự `é` và token ASCII 48 ký tự có số byte khác nhau.
   Đã tái hiện `RangeError: Input buffers must have the same byte length` bằng request giả.
   Đây là lỗi xử lý đầu vào có thể làm request lỗi, không có bằng chứng bypass CSRF.
   Sửa bằng so byte length rồi timingSafeEqual, trả 403 cho đầu vào sai.
2. **Upload giữ toàn bộ request trong RAM.** `helpers/multipart.js` tích lũy chunks;
   write-up mặc định 100MB/tệp × tối đa 20 tệp/đội. Cần quota, timeout, hạn mức đồng thời
   và kiểm thử tải; dùng file tạm/streaming khi triển khai thực tế.
3. **Audit có thể mất sự kiện mà không làm hỏng kết quả chấm.**
   `battle_log.append` bắt lỗi và ghi logger. Đây là lựa chọn tránh ảnh hưởng nộp cờ,
   nhưng cần cảnh báo độ đầy đủ audit, giám sát lỗi và đối chiếu StolenFlags trước công bố.
4. **Bí mật trong file được Git theo dõi.** `config.yml` chứa thông tin xác thực;
   `git ls-files` xác nhận file được theo dõi. Chưa kết luận repo đã công khai.
   Tách cấu hình triển khai khỏi source; thay bí mật nếu bản source/lịch sử đã chia sẻ.
   Không đưa password/token vào báo cáo hoặc gói cho thí sinh.
5. **Docker chỉ mới có workaround đã kiểm chứng trong phiên hiện tại.** Gắn ổ VHDX
   bằng quyền Administrator đã sửa được; chưa kiểm chứng sau reboot. Cần thử bật từ máy
   vừa khởi động trong diễn tập, có máy/tài khoản BTC dự phòng và phương án khi mất điện.
6. **Kiểm thử chưa được đóng gói thành cổng kiểm tra phát hành.** package.json website
   chưa có test script; chưa thấy CI trong checkout. Một số test lab cũ không collect
   vì import `sandbox/app/app.py` không tồn tại ở layout hiện tại.

## 5. Bằng chứng kiểm thử

| Bộ kiểm tra | Kết quả | Phạm vi chứng minh |
|---|---|---|
| node --test tests/teamName.test.js tests/incidents.test.js | 18 pass | Định danh tên đội, sự cố, phân quyền và CSRF trong harness; SQLite in-memory. |
| pytest labs/meko_boutique/tests/test_round_schedule.py -q | 29 pass | Lịch tick/preview/pause/slot/timing với clock và DB giả. |
| pytest labs/full_rounds/tests/test_sandbox.py -q | 8 pass | Topology/provisioning và checker Web/Crypto trên app/dịch vụ test cục bộ. |
| docker compose exec -T ticker python -m unittest discover -s /app/tests -q | 9 pass | Xuất nhật ký, loại bí mật và các hành vi có mock trong test backend. |
| test_tick_flow.py + test_forcad_integration.py, chạy cùng test_round_schedule.py | 2 lỗi collect | ModuleNotFoundError app; test_checker.py trỏ tới sandbox/app. Không coi bộ này là pass. |
| meko.py status | Lỗi cp1252; chạy lại với -X utf8 đọc được trạng thái | Lỗi console có thể tái hiện; Docker running không đồng nghĩa SSH/collector sẵn sàng. |

Tổng **64 ca pass trong bốn bộ riêng**; không phải 64 ca E2E trên sandbox thật.
Không thử tải, cài sạch, restore, truy cập từ máy khác, giao diện sau đăng nhập,
hay bắt đầu vòng thi thật trong lần rà soát này.

## 6. Trình tự nghiệm thu đề xuất

1. **Chốt nguồn triển khai:** một workspace, một cấu hình hai lab, sửa launcher/bridge;
   ghi commit hoặc bản source, cấu hình không bí mật và phiên bản schema.
2. **Thông mạng và bộ chấm:** SSH checker → một collector → CHECK/PUT/GET Web và Crypto
   cho đủ 3 đội; xác minh đường truy cập từ máy thi và quyền SSH vá.
3. **Chốt roster và thể lệ:** đủ 3 tài khoản đội, mapping/token khớp; lịch xem đề,
   tick, checker, hai round, thời gian nghỉ, điều kiện thắng/hòa và hạn write-up.
4. **Sửa lỗi có thể phá buổi thi:** preflight, archiver/cài sạch, CSRF byte length,
   hạn mức login/upload và định danh write-up theo lượt.
5. **Diễn tập riêng:** đăng nhập → nộp cờ các trường hợp → điểm/SLA → pause → chuyển
   round → đóng/lưu → tải lại; có log, kết quả kỳ vọng và người ký nghiệm thu.
6. **Backup và restore thử:** khôi phục đầy đủ ở nơi khác; đo thời gian phục hồi.
7. **Trước giờ mở:** khóa roster, kiểm tra từ máy thí sinh, đồng bộ giờ, đủ đĩa/RAM,
   thu hồi mật khẩu thử, xác nhận người trực và kênh báo sự cố; chỉ mở sau khi P0 đạt.

## 7. Tự đánh giá theo agent-self-evaluation

| Tiêu chí | Điểm | Bằng chứng / giới hạn |
|---|---|---|
| Chính xác | 4/5 | Có SQL/HTTP/process/test thực tế; chưa kiểm VM vì SSH timeout. |
| Đầy đủ | 4/5 | Bao phủ vòng đời thi; chưa có E2E, load, reboot, restore. |
| Rõ ràng | 5/5 | Tách phần đã có, lỗi tái hiện được và phần chưa nghiệm thu. |
| Khả năng thực hiện | 5/5 | Có ưu tiên, tiêu chí đạt và trình tự nghiệm thu cho 2 round/3 đội. |
| Ngắn gọn | 4/5 | Báo cáo chi tiết; phần trả lời chat chỉ giữ điểm quyết định. |

Trung bình 4.4/5. Cải thiện quan trọng nhất là kiểm VM sau khi có kết nối và chạy
diễn tập cô lập. Người dùng có thể đối chiếu bằng snapshot và chạy lại các lệnh test;
không coi trạng thái HTTP 200 hay điểm đánh giá là bảo đảm cuộc thi không có lỗi.
