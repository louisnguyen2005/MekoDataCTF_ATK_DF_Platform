# Đã làm gì để bảo vệ ForcAD, Meko, Docker và mạng pool

Cập nhật ngày 18/11/2026. Các thay đổi đã có trong mã nguồn và cấu hình.

| Phần | Đã làm gì |
|---|---|
| ForcAD | Thêm giới hạn đăng nhập quản trị và Admin API. Bổ sung giới hạn IP ở `/flags` bên cạnh giới hạn theo token đội. |
| Website Meko | Kiểm tra kích thước lô flag trước khi gửi sang ForcAD, trả `413` nếu vượt 10 KiB. Script và nút nộp trên web dùng chung `POST /scoreboard/submit`. Thêm tùy chọn bắt buộc HTTPS. |
| Docker | Đặt trần CPU, RAM và PID cho 13 service, giới hạn dung lượng log Docker, giảm quyền và đặt filesystem gốc của bridge ở chế độ chỉ đọc. |
| Mạng pool, SSH và checker | Thêm công cụ và mẫu tạo quy tắc `nftables` cho từng pool. Bridge kiểm tra host key SSH bằng `known-hosts` riêng của pool. |

Đã chạy **32 bài kiểm thử cục bộ** và kiểm tra cấu hình Compose. Còn cần nghiệm
thu Nginx và container trên Docker Engine đang chạy, kiểm tra kết nối checker và
áp dụng ACL với CIDR thật của pool thi. Các giới hạn dưới đây dành cho hạ tầng và
đường quản trị.

## ForcAD và Nginx

| Luồng | Ngưỡng khởi điểm | Xử lý |
|---|---|---|
| `/api/admin/login/` | 2 yêu cầu/giây/IP, cho phép burst 8 | `429` và `Retry-After: 1` khi vượt. Admin API vẫn xác thực phiên như trước. |
| `/api/admin` | 30 yêu cầu/giây/IP, burst 60, tối đa 20 kết nối/IP | Dùng ngân sách riêng với `/flags`. IP là địa chỉ peer mà Nginx thấy, nên nhiều công cụ có thể chia sẻ ngân sách khi đi qua cùng proxy. |
| `/flags` | 2 yêu cầu/giây/token. Thêm 30 yêu cầu/giây/IP, burst 30, tối đa 10 kết nối/IP. Body tối đa 10 KiB. | Giới hạn IP cũng áp dụng khi thiếu token. ForcAD vẫn xác thực token đội và chấm flag. |

Nginx chờ header tối đa 10 giây và giới hạn khoảng chờ giữa các lần đọc body
ở mức 15 giây. `authentication.py` từ chối JSON sai dạng và giữ thông báo xác
thực chung. ForcAD vẫn xuất bản cổng `127.0.0.1:18080`; cổng này dành cho máy tổ
chức và các đường quản trị đã được cho phép.

Nguồn gồm [Nginx](../platform/ForcAD-demo/docker_config/nginx/http.conf.template)
và [đăng nhập Admin API](../platform/ForcAD-demo/backend/services/admin/viewsets/authentication.py).

## Website Meko và script nộp flag

- Nút nộp và script dùng `POST /scoreboard/submit` với cookie phiên và CSRF hiện
  tại. Hạn mức mặc định vẫn là 2 yêu cầu/giây, 1 yêu cầu đang xử lý mỗi đội và
  tối đa 100 flag mỗi lô. Sau khi chuyển danh sách flag thành JSON gửi ForcAD,
  Meko kiểm tra trần 10 KiB theo byte UTF-8. Lô quá lớn nhận `413` trước khi chấm.
  Nếu Nginx ForcAD trả `413`, Meko giữ mã đó để script chia lô nhỏ hơn.
- Khi reverse proxy HTTPS đã hoạt động, đặt `WEBSITE_REQUIRE_HTTPS=1` và chỉ
  khai báo IP/CIDR proxy thực tế trong `WEBSITE_TRUSTED_PROXIES`. Website từ chối
  yêu cầu không được xác nhận là HTTPS và cấp cookie `Secure`. Tại firewall,
  chỉ cho proxy tới cổng gốc Meko. `WEBSITE_REQUIRE_HTTPS=0` là cấu hình ban đầu
  cho các môi trường LAN còn dùng HTTP.
- Các hạn mức đăng nhập, upload, SSE và polling đã triển khai trước đó được mô
  tả chi tiết trong [đề xuất giới hạn tải](DE-XUAT-GIOI-HAN-TAI-WEBSITE-MEKODATACTF.md).

Nguồn gồm [route nộp flag](../platform/MekoDataCTF_Website/routes/scoreboard.js)
và [mẫu cấu hình website](../platform/MekoDataCTF_Website/.env.example).

## Docker Compose và máy chủ

| Service | CPU tối đa | RAM tối đa | PID tối đa |
|---|---:|---:|---:|
| Mặc định, gồm bridge và nginx | 1 | 512 MiB | 128 |
| Celery | 2 | 1 GiB | 256 |
| Redis | 1 | 768 MiB | 128 |
| RabbitMQ | 1 | 1 GiB | 256 |
| PostgreSQL | 2 | 1536 MiB | 384 |

Đây là các trần ban đầu. Điều chỉnh các biến `FORCAD_SERVICE_*`,
`FORCAD_CELERY_*`, `FORCAD_REDIS_MEMORY`, `FORCAD_RABBITMQ_*` và
`FORCAD_POSTGRES_*` trong `.env` cạnh Compose dựa trên tải diễn tập. Theo dõi
OOM, restart và độ trễ checker. Các ngân sách này có hiệu lực sau khi recreate
service từ cấu hình Compose chính.

Các service dùng `no-new-privileges` và xoay log stdout/stderr của Docker ở
10 MiB × 3 tệp. Nginx và bridge bỏ capability `NET_RAW`. Bridge dùng root
filesystem chỉ đọc với vùng ghi dành riêng cho runtime và state, không publish
cổng ra host. Các thiết lập này vẫn cần diễn tập với image đang dùng. Log tự ghi
vào volume, dữ liệu PostgreSQL, SQLite và write-up cần theo dõi dung lượng và
sao lưu riêng. Repo vẫn cần quy trình quản lý và đổi thông tin xác thực theo
chính sách BTC nếu các giá trị cũ đã được chia sẻ.

Nguồn gồm [Compose chính](../platform/ForcAD-demo/docker-compose.yml).

## Mạng pool, SSH và checker

1. Sao chép `ops/pool-access.example.json` thành policy riêng cho pool và máy đích.
   Thay toàn bộ CIDR mẫu bằng CIDR thật. `management_cidrs` là IP nguồn mà máy
   đích sẽ thấy sau bastion/NAT. Công cụ từ chối policy có mạng đội chồng lên
   mạng quản trị hoặc cổng sai kiểu/sai phạm vi.
2. Dùng `block_team_input: true` trên checker riêng. Nếu máy đích cùng phục vụ
   một website cho thí sinh, dùng `false` và chỉ liệt kê cổng TCP quản trị trong
   `protected_tcp_ports`. Quy tắc giữ lưu lượng phản hồi của kết nối đã thiết lập
   để checker tiếp tục nhận phản hồi từ challenge.
3. Tạo cấu hình trên Linux có `nftables`. Lệnh Python chỉ xuất quy tắc ra stdout.

   ```sh
   python3 ops/pool_access.py ops/<pool>/pool-access.json > meko-pool.nft
   sudo nft -c -f meko-pool.nft
   ```

4. Trước khi áp dụng, giữ kênh console ngoài SSH hoặc phiên quản trị dự phòng.
   Sau khi `nft -c` qua và đối chiếu CIDR/cổng, nạp bằng `sudo nft -f meko-pool.nft`
   trên máy đích thích hợp. Khi đã có bảng cùng tên, dùng `--replace` để tạo tệp
   cập nhật rồi kiểm tra lại bằng `nft -c`. Hoàn tác lớp này bằng
   `sudo nft delete table inet meko_pool_guard`.
5. Xác nhận từ phía quản trị rằng vẫn SSH được. Từ phía đội, xác nhận các cổng
   quản trị bị chặn và các cổng challenge hợp lệ vẫn đi được. Bộ quy tắc này
   chỉ áp vào INPUT của máy Linux đích. ACL/switch của pool vẫn cần tách mạng đội
   và quản trị, chống giả địa chỉ nguồn và chặn truy cập tới các máy hoặc cổng
   Docker chuyển tiếp nằm ngoài INPUT của máy đó.

Bridge Compose kiểm tra host key nghiêm ngặt mặc định. Mỗi pool có tệp
`known-hosts` riêng. Trước khi chuyển pool hoặc sau khi dựng lại VM, kiểm tra
fingerprint qua kênh quản trị tin cậy rồi cập nhật `ops/<pool>/known-hosts`.
Cập nhật `POOL` và `MEKO_BRIDGE_SSH_KEY` nếu cần, recreate bridge, rồi kiểm tra
SSH trên trang quản trị trước khi bật collector. `MEKO_BRIDGE_SSH_STRICT=0`
chỉ dành cho diễn tập tương thích và dùng lại chính sách trong SSH config.

Nguồn gồm [công cụ tạo ACL](../ops/pool_access.py), [mẫu policy](../ops/pool-access.example.json)
và [hướng dẫn đổi pool](../khoi-dong/README.md#đổi-pool).

## Kiểm thử, áp dụng và hoàn tác

- Kiểm thử local chạy bằng `node --test tests/*.test.js` trong thư mục website
  Meko và `python -m unittest discover -s ops -p test_pool_access.py` cùng
  `python -m unittest discover -s khoi-dong -p test_bridge.py` từ gốc repo.
- Trên bản diễn tập, kiểm tra Compose rồi build lại nginx để template mới có
  hiệu lực. Chạy `docker compose exec -T nginx nginx -t` sau khi khởi động.
  Kiểm tra đăng nhập Admin, lô flag hợp lệ và quá lớn, bảng điểm, collector và
  nhịp chấm bình thường của ba đội trước khi lên máy thi.
- Trong khung bảo trì, lưu bản code/image/config trước đó và backup dữ liệu.
  Chạy `docker compose up -d --build` từ `platform/ForcAD-demo` và triển khai
  lại website theo quy trình đang dùng. Khi cần hoàn tác, quay về image/code và
  cấu hình cũ, giữ volume và dữ liệu đội. Bỏ `WEBSITE_REQUIRE_HTTPS=1` nếu quá
  trình chuyển đổi TLS phải lùi lại.

32 bài kiểm thử đã qua, gồm 24 ca website, 5 ca bridge và 3 ca tạo ACL. Compose
đã được kiểm tra ở tầng cấu hình. Docker Engine chưa kết nối được tại thời điểm
kiểm thử nên `nginx -t`, trần tài nguyên thực tế, SSH tới checker và ACL của pool
thi còn chờ nghiệm thu.
