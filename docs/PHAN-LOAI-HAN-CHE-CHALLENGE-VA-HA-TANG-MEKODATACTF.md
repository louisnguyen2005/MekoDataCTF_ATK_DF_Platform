# Phân loại hạn chế của challenge và hạ tầng MekoDataCTF

Đối chiếu `vuln_web.md` với mã nguồn và Docker Compose trong workspace ngày
18/11/2026. Các trạng thái «đã có» bên dưới dựa trên mã nguồn hoặc cấu hình.
`docker compose config --quiet` đọc được cấu hình, nhưng Docker Engine trên máy
này chưa kết nối được, nên chưa xác minh container đang chạy, ACL của pool hay
cấu hình có hiệu lực trên máy thi.

Các thay đổi triển khai sau bản rà soát này nằm trong
[hướng dẫn bảo vệ ForcAD, Meko, Docker và pool](TRIEN-KHAI-BAO-VE-FORCAD-MEKO-DOCKER-VA-POOL.md).

| Thành phần | Giới hạn đã có | Hạn chế hoặc việc còn cần xử lý |
|---|---|---|
| Challenge Round 1 và 2 | Round 1 có kiểm soát kích thước upload và ranh giới tệp mô phỏng. Mỗi process Crypto Round 2 giới hạn 96 kết nối, timeout socket 25 giây và dòng JSON 16 KiB. Unit Crypto có một số giới hạn quyền và tự khởi động lại khi lỗi. | Web và Crypto dùng chung VM đội. Cần chốt quota CPU, RAM, tiến trình, file descriptor và đĩa theo từng VM/service. Theo dõi SQLite/WAL và tốc độ restart. Đo tải hợp lệ của checker và người chơi trước khi chốt ngưỡng. |
| ForcAD | Nginx bảo vệ `/flags` với 2 request/giây theo token, 10 kết nối/IP tại route và body tối đa 10 KiB. Chấm điểm và điều hành giải thuộc ForcAD. | Cấu hình đã rà chưa thể hiện throttle riêng cho đăng nhập Admin API. Cần kiểm tra quyền truy cập qua localhost/VPN, vòng đời token và tính tương thích giữa giới hạn kích thước lô của ForcAD và Meko. |
| Website Meko | Mã hiện tại đã có giới hạn đăng nhập/đăng ký, bcrypt bất đồng bộ, giới hạn nộp theo đội, quota upload, giới hạn SSE và polling. Nút nộp và script cùng gọi `POST /scoreboard/submit`. | Cần kiểm tra triển khai HTTPS, cookie Secure, proxy tin cậy, quyền truy cập `.env` và SQLite, cùng cách bảo vệ tài khoản BTC. Bộ đếm hiện trong một process nên cần bộ đếm chung trước khi nhân bản website. |
| Docker Compose và máy chủ | ForcAD publish `127.0.0.1:18080`; các service DB/broker trong Compose chính không publish cổng host. Compose có service `bridge`, mạng điều khiển nội bộ và mạng egress riêng. Bridge không publish `18090` và không mount Docker socket. | Chưa thấy quota CPU/RAM/PID trên các service trong Compose chính. Cần rà quyền người dùng/capabilities, dung lượng volume, log rotation, sao lưu ngoài host và thử khôi phục. |
| Mạng pool, SSH và checker | Mỗi pool có cấu hình SSH và `known-hosts` riêng cho bridge. Collector dùng đường SSH tới checker để chấm. | ACL thật của pool cần được kiểm tra sau mỗi lần đổi pool. Tách lưu lượng thi, kiểm tra và quản trị. Giữ khóa SSH, token quản trị/checker/bridge và dữ liệu thật ngoài VM đội. |

## Challenge và VM đội

- **Giữ theo luật thi** gồm SQLi, IDOR, truy cập tệp mô phỏng, JWT `alg=none` và
  public backup của Round 1, cùng Curveball, padding oracle và ECDSA nonce của
  Round 2. Tài liệu rà soát chưa ghi nhận đường thực thi lệnh hệ điều hành trực tiếp
  trong logic challenge đã đọc.
- **Bảo vệ vùng chạy** bằng quota tài nguyên, giám sát I/O và số kết nối, chính
  sách lưu SQLite/WAL phù hợp vòng đời flag, cùng bản snapshot để khôi phục VM.
  Đặc biệt giữ đủ tài nguyên cho web Round 1 và checker khi Crypto chạy chung VM.
- **Luật truy cập và tải** do BTC chốt. Đo theo lưu lượng challenge hợp lệ, gồm bài
  cần nhiều truy vấn, rồi mới cấu hình timeout và ngưỡng kết nối. Các cổng quản trị,
  checker, host Docker, DB và broker thuộc phạm vi riêng.

Nguồn gồm [dịch vụ Crypto](../labs/full_rounds/round2/crypto_ad/service.py),
[unit systemd](../labs/full_rounds/provisioning/templates/meko-crypto.service.j2)
và [cấu hình Round 2](../labs/full_rounds/round2/lab.json).

## ForcAD và đường nộp flag

- **ForcAD** sở hữu xác thực quản trị, bộ chấm, API nội bộ và chính sách `/flags`
  của Nginx. Bổ sung bảo vệ đăng nhập quản trị và rà việc lưu token. Repo vẫn
  theo dõi một số tệp cấu hình chứa thông tin xác thực; cần kiểm tra trạng thái
  thu hồi hoặc thay thế của các giá trị đã được chia sẻ.
- **Meko** áp hạn mức trước khi chuyển yêu cầu tới ForcAD. Mặc định tối đa 2
  request/giây, 1 request đang xử lý mỗi đội và 100 flag mỗi lô. Hạn mức đội
  dùng chung cho script và web. `429` có `Retry-After`.
- **Điểm giao giữa hai hệ thống** là lô flag hợp lệ theo số phần tử vẫn có thể
  vượt trần 10 KiB khi mã hóa thành JSON. Chốt kích thước lô theo byte và mã lỗi
  trả về khi diễn tập. Chuẩn bị ca ba đội chung IP để xác nhận giới hạn Nginx và
  giới hạn theo đội tại Meko hoạt động cùng nhau.

Nguồn gồm [cấu hình Nginx](../platform/ForcAD-demo/docker_config/nginx/http.conf.template),
[đăng nhập ForcAD](../platform/ForcAD-demo/backend/services/admin/viewsets/authentication.py)
và [route nộp flag Meko](../platform/MekoDataCTF_Website/routes/scoreboard.js).

## Website Meko

- **Đã cập nhật từ báo cáo gốc**: bcrypt bất đồng bộ trong luồng web, giới hạn
  đăng nhập và đăng ký, giới hạn kết nối scoreboard, quota write-up mặc định
  25 MiB/tệp, 200 MiB/đội và 600 MiB toàn hệ thống. Write-up ghi theo luồng vào
  tệp tạm. Các ngưỡng deploy có thể được ghi đè bằng cấu hình.
- **Cần xác minh trên máy thi**: HTTPS từ phía người dùng, nguồn IP do proxy
  chuyển tới, cookie Secure, backup SQLite và write-up, diễn tập tải và hoàn tác.
  Tách quyền file hoặc ACL của tài khoản vận hành theo hệ điều hành đang dùng.

Nguồn gồm [cấu hình website](../platform/MekoDataCTF_Website/.env.example) và
[kế hoạch giới hạn tải](DE-XUAT-GIOI-HAN-TAI-WEBSITE-MEKODATACTF.md).

## Docker, Docker host và mạng pool

- **Docker** chịu trách nhiệm cách ly service, cổng publish, quyền tiến trình,
  giới hạn cgroup, bind mount và volume. Bridge điều khiển collector trong
  container. Đánh giá thêm quota và khả năng phục hồi ở lớp máy chủ.
- **Mạng pool** chịu trách nhiệm ACL của VM, định tuyến, bảo vệ lưu lượng ở biên
  và truy cập SSH/management. Mạng `bridge-control` của Compose chỉ mô tả ranh
  giới giữa container. Cần xác minh riêng ranh giới trên pool thật để thí sinh
  kết nối được cổng challenge đúng luật và checker đi được đường chấm điểm.
- **Khi đổi pool** kiểm tra `POOL`, `management-config`, khóa SSH và địa chỉ VM.
  Bridge giữ `known-hosts` theo pool. Kiểm tra trạng thái SSH trên trang quản trị
  trước khi bật collector.

Nguồn gồm [Compose chính](../platform/ForcAD-demo/docker-compose.yml) và
[hướng dẫn đổi pool](../khoi-dong/README.md#đổi-pool).
