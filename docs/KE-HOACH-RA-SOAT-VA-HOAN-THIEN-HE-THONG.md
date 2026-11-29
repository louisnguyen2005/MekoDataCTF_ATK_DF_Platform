# Kế hoạch rà soát và hoàn thiện MekoDataCTF

Ngày lập: 16/11/2026. Trạng thái: đề xuất; chưa triển khai thay đổi mã nguồn trong lượt rà soát này.

## 1. Phạm vi và kết quả kiểm tra

Đã đọc các luồng website Express/SQLite, đăng nhập/phân quyền/CSRF, đồng bộ đội và token,
nộp flag, bảng điểm SSE, upload write-up, cấu hình lab/collector, vòng đời ForcAD,
ghi nhật ký và lưu hồ sơ; đối chiếu topology full_rounds và Docker Compose.

Kiểm tra tại thời điểm rà soát: trang chủ, API trạng thái bảng điểm và API tick trả HTTP 200;
các container ForcAD được kiểm tra đều đang chạy. Đây là kiểm tra hoạt động cơ bản,
chưa phải kiểm thử tải, pentest hoặc nghiệm thu hạ tầng CyberRange/OpenStack.

Các điểm đã có và cần giữ: phân quyền đội trưởng/thành viên/BTC, CSRF, token nộp cờ
lấy phía server, lọc trường công khai của scoreboard, gom/cache dữ liệu SSE,
khóa vòng đời và chống nộp cờ trùng, bản lưu cuộc thi và bản xuất nhật ký dành cho BTC.

## 2. Phát hiện cần xử lý

| Ưu tiên | Bằng chứng trong hệ thống | Hướng xử lý và nghiệm thu |
|---|---|---|
| P1 | writeupService.js require('archiver'), nhưng package.json và dependency gốc trong package-lock.json chưa khai báo. Máy hiện tại resolve được từ node_modules. | Khai báo và khóa phụ thuộc; thử cài sạch trong thư mục kiểm thử. Khởi động, nộp/tải write-up và xuất ZIP phải thành công. Chưa thực hiện cài sạch trong lượt này. |
| P1 | csrf.js so sánh số ký tự trước timingSafeEqual(Buffer,...). Token Unicode cùng số ký tự có thể khác số byte; đã tái hiện ERR_CRYPTO_TIMING_SAFE_EQUAL_LENGTH bằng Node. | So sánh độ dài Buffer và trả 403 cho token sai. Kiểm tra Unicode, token thiếu/sai/đúng, JSON và multipart. |
| P1 | Dropdown lấy PROFILES, collector lấy cau-hinh.conf và lab.json; chọn lab không triển khai VM. | Thêm kiểm tra sẵn sàng trước khi bắt đầu: lab/collector/pool/roster/SSH/agent/dịch vụ. Hiển thị rõ lab đã khai báo và lab sẵn sàng. Không tự tạo pool từ thao tác chọn lab. |
| P1 | Team.forcadCandidates và forcadSync ghép đội theo tên/slug; token dùng cả để vào đội và nộp cờ. | Dùng liên kết ID ổn định giữa website–ForcAD–VM; tách mã mời đội và token nộp cờ. Kiểm tra xoay mã mời không làm gián đoạn nộp cờ. Có migration tương thích dữ liệu cũ. |
| P1 | Nhật ký ghi sau xử lý request, ở transaction khác; append gặp lỗi thì ghi log rồi tiếp tục. Sự kiện không có competition_id riêng. | Bổ sung ID lượt thi cho sự kiện, cờ, write-up và bản lưu. Thiết kế ghi bền vững/retry và cảnh báo thiếu audit. Kiểm thử nộp cờ đồng thời với đóng/lưu/chơi lại; kiểm tra khả năng bỏ sót sự kiện tại ranh giới này. StolenFlags vẫn là nguồn xác nhận capture. |
| P1 | Bản lưu hiện nằm trong PostgreSQL; website dùng SQLite WAL và write-up nằm trên filesystem riêng. | Sao lưu phối hợp PostgreSQL + SQLite + write-up + cấu hình không chứa bí mật trong bản chia sẻ; thử phục hồi ở nơi khác. JSON tải về không thay thế toàn bộ bản sao lưu vận hành. |
| P2 | Login/register chưa có giới hạn số lần thử tại route đã đọc. Multipart giữ toàn bộ upload trong RAM, mặc định tới 100 MB/tệp. | Hạn mức đăng nhập theo tài khoản/IP; upload streaming ra tệp tạm, quota và timeout. Kiểm thử nhiều upload đồng thời; vẫn giữ xử lý payload khai thác hợp lệ trên dịch vụ bài thi. |
| P2 | Web gửi flag qua proxy; source_ip tại receiver thường là peer trung gian. Request bị nginx chặn chưa vào nhật ký DB. | Request ID xuyên website→nginx→receiver; lưu IP theo trust boundary rõ ràng; lưu/rotate access log và tổng hợp 429/413/5xx. Không tin X-Forwarded-For do client tự gửi. |
| P2 | Snapshot ForcAD chưa chứa danh sách thành viên/write-up của website; bảng writeups chưa có ID cuộc thi hoặc vòng. | Gói kết quả liên kết roster, điểm, nhật ký, write-up và phiên bản bài thi; chốt hạn nộp và phiên bản write-up. Bản chia sẻ loại token, flag và thông tin cá nhân không cần thiết. |

Vị trí chính: platform/MekoDataCTF_Website/{middlewares/csrf.js,models/Team.js,
services/forcadSync.js,services/writeupService.js,helpers/multipart.js,config/schema.sql};
platform/ForcAD-demo/backend/lib/storage/{lab_profile.py,competition.py,battle_log.py};
khoi-dong/{cau_hinh.py,cau-hinh.conf}.

## 3. Thứ tự triển khai

### Giai đoạn 1 — Ổn định bản hiện tại

- Ghi lại baseline: phiên bản mã, cấu hình không chứa bí mật, schema và bảng điểm mẫu.
- Sửa khai báo dependency và xử lý CSRF theo byte.
- Chạy cài sạch ở môi trường riêng; kiểm tra đăng nhập, tạo/vào đội, nộp cờ, write-up, xuất/tải dữ liệu.
- Nghiệm thu: các luồng đang dùng giữ nguyên hành vi; thay đổi có đường hoàn tác.

### Giai đoạn 2 — Định danh và vận hành lượt thi

- Thêm competition_id và liên kết website_team_id/forcad_team_id/host ổn định.
- Tách mã mời và token nộp cờ; chuẩn hóa nguồn cấu hình lab.
- Bổ sung màn hình kiểm tra sẵn sàng: Docker, bridge, SSH, collector phục vụ đúng lab,
  agent trả lời, roster khớp, cổng dịch vụ truy cập được.
- Nghiệm thu: lab chưa sẵn sàng có lý do cụ thể; đổi tên đội không đổi đội nhận điểm;
  bắt đầu lượt mới không trộn nhật ký/write-up với lượt trước.

### Giai đoạn 3 — Nhật ký, báo cáo và phục hồi

- Củng cố audit ở ranh giới nộp cờ/đóng cuộc thi; thêm retry và chỉ báo độ đầy đủ dữ liệu.
- Thêm danh sách các lượt thi đã lưu, tìm kiếm, xem tóm tắt và tải lại hai loại JSON.
- Xuất kết quả CSV/XLSX và gói báo cáo: xếp hạng, điểm thành phần, first blood,
  ma trận tấn công, SLA theo tick, sự cố và write-up liên quan.
- Đính kèm phiên bản lab/checker, thể lệ/tính điểm và SHA-256 của tệp xuất.
  Hash giúp đối chiếu toàn vẹn; không tự chứng minh tính xác thực nếu thiếu nơi lưu hash đáng tin cậy.
- Sao lưu và thực hiện phục hồi thử PostgreSQL, SQLite và write-up.
- Nghiệm thu: báo cáo đối chiếu được với capture và quy tắc tính điểm;
  có biên bản phục hồi, các file được tải lại sau khi chơi lượt khác.

### Giai đoạn 4 — Bảo vệ và kiểm thử tải

- Đo baseline CPU/RAM, độ trễ nộp cờ, độ trễ bảng điểm, thời gian checker và kích thước log.
- Áp dụng hạn mức login/upload/SSE/submit theo từng luồng; không lấy một ngưỡng chung.
- Thử dần số người xem/kết nối đồng thời; chỉ công bố quy mô đã đo được.
- Xác minh đường Internet thực tế của VM, cả IPv4/IPv6 và management interface;
  triển khai chế độ mạng thi theo allowlist nếu thể lệ yêu cầu hạn chế AI.
- Xác minh quyền OpenStack/QoS. Các VM đội và checker cùng LAN, nên bảo vệ chỉ
  tại router không đủ bao phủ lưu lượng chéo đội. Bảo vệ checker và giới hạn lưu lượng
  tại tầng hạ tầng khi nền tảng hỗ trợ; không coi đây là bảo đảm chống mọi DDoS.
- Nghiệm thu: dưới tải mục tiêu không cộng điểm trùng, không làm lỗi luồng checker,
  không khóa SSH quản trị; có số đo và cấu hình hoàn tác.

### Giai đoạn 5 — Thực nghiệm phục vụ luận văn

- Chuẩn bị ca kiểm thử: đúng/sai/trùng/cờ của mình/hết hạn, gián đoạn collector,
  dịch vụ DOWN, tạm dừng/tiếp tục, đóng/lưu và chơi lại.
- Mỗi ca ghi đầu vào, kỳ vọng, kết quả thực tế, log và phiên bản triển khai.
- Báo cáo độ đúng tính điểm, độ trễ p50/p95, tỷ lệ checker hoàn thành,
  tỷ lệ audit ghi thành công và thời gian phục hồi. Tách lỗi hạ tầng khỏi lỗi dịch vụ đội.
- Có thể so sánh trước/sau một cải tiến với cùng workload và nhiều lần lặp;
  không dùng bảng xếp hạng làm bằng chứng duy nhất về tiến bộ người học.

## 4. Ý tưởng đáng phát triển

1. Bảng điều hành BTC: sẵn sàng thi, đồng bộ đội/token, cảnh báo checker/audit/disk,
   thao tác vận hành và hướng dẫn xử lý sự cố trong một trang.
2. Xem lại diễn biến từ bản lưu: lọc theo đội/bài/tick và phát lại capture/health trên timeline.
   Đây là phát lại sự kiện đã ghi, không phải tái hiện packet hay phiên khai thác.
3. Trang thư viện lab: mô tả mục tiêu, số đội, tài nguyên, cổng, checker, phiên bản và kết quả kiểm tra sẵn sàng.
4. Báo cáo thực nghiệm tự động: biểu đồ điểm, SLA, ma trận tấn công và bảng kiểm thử;
   có bản ẩn danh để đưa vào luận văn.
5. Write-up gắn với sự kiện: đội, bài, lượt thi, người nộp, hạn nộp, phiên bản và hash;
   BTC đối chiếu lời giải với dữ liệu chấm.
6. Bảng điểm nhẹ: chế độ bảng 2D cho máy yếu và màn hình trình chiếu BTC,
   dùng cùng dữ liệu với bản đồ hiện tại.

Ưu tiên đề xuất: giai đoạn 1 → 2 → 3; sau đó giai đoạn 4 và 5 theo mục tiêu thực nghiệm.
Chưa ưu tiên thêm bài mới hoặc mở rộng đồ họa trước khi nghiệm thu các luồng cốt lõi.

## 5. Tài liệu kỹ thuật tham chiếu

- SQLite Online Backup API: https://www.sqlite.org/c3ref/backup_finish.html
- NGINX request limiting (key, burst, delay): https://nginx.org/en/docs/http/ngx_http_limit_req_module.html
- OpenStack Neutron QoS (cần đối chiếu backend/phiên bản/quyền triển khai thực tế):
  https://docs.openstack.org/neutron/2025.2/admin/config-qos.html

Giới hạn rà soát: chưa chạy cài sạch, thử tải, phục hồi, pentest hoặc kiểm tra trực tiếp
các route/giao diện mạng trên VM. Những mục này là công việc nghiệm thu trong kế hoạch,
không được xem là đã hoàn thành chỉ từ kiểm tra HTTP 200 hoặc container đang chạy.
