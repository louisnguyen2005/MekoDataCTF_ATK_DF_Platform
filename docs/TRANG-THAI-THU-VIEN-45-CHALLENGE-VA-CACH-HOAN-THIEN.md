# Trạng thái 45 challenge mới và đường đưa vào kỳ thi

Ngày 08/12/2026. Tài liệu này mô tả mã nguồn đã có và các cổng còn thiếu. **Không có challenge mới nào trong 45 bài được xác nhận hoạt động trọn luồng trên pool 154.** Các bài đang chạy của round hiện tại là bộ khác.

| Nhóm | Số bài | Đã có | Còn thiếu để dùng thật |
|---|---:|---|---|
| Web | 10 | Service, checker CHECK/PUT/GET; kiểm thử container cách ly 10/10 hai tick | Tạo package version mới, deploy VM, gắn ForcAD, thử khai thác/vá và scoring |
| Crypto | 10 | Service, checker CHECK/PUT/GET; kiểm thử container cách ly 10/10 hai tick | Như Web; xác minh từng đường khai thác và giới hạn cờ |
| Pwn | 10 | C source biên dịch được, Dockerfile, TCP checker và `tcp_flagd.py` | Tích hợp flagd vào container/VM, phân cổng, chọn checker, thử khai thác/vá từng bài |
| Reverse | 10 | C source biên dịch được, Dockerfile, TCP checker và `tcp_flagd.py` | Như Pwn; phát hành binary cho đội và xác minh token/đường lấy cờ |
| Blockchain | 5 | Solidity source và tài liệu ý tưởng | Foundry/Anvil hoặc RPC riêng từng team, deployer, lưu địa chỉ contract, checker on-chain CHECK/PUT/GET, reset tick |

## Những thay đổi đã làm

- Checker Web kiểm tra thao tác công khai theo từng biến thể; `crypto.lcg.predict` đã sửa lỗi `/public`.
- Script `labs/challenge_library/test_http_variants.py` chạy kiểm thử CHECK/PUT/GET hai tick. Kết quả Web 10/10, Crypto 10/10 trong container cách ly.
- 20 checker TCP cho Pwn/Reverse cùng flagd lưu locator và cập nhật `/flag.txt`. Thử một adapter local: CHECK, PUT, GET và xác nhận file cờ đổi. Toàn bộ mã C Pwn/Reverse biên dịch thành công. `uaf_archivist` không còn lộ cờ khi xem note trước khi free.
- `ops/challenge_deploy/runtime.py` là lệnh khởi chạy thủ công cho Web/Crypto đã được lưu bằng `agent.py`: đối chiếu file với archive, build Docker image, cấp volume, giới hạn container, đợi `/health`. **Lệnh này chưa được kiểm chứng thành công end-to-end; chưa nằm trong giao diện admin hay thao tác apply của agent.**

## Đường xử lý còn thiếu

1. Hoàn tất runtime: build thử thành công, cho `agent.py apply/remove/rollback` điều khiển container, quản lý cổng và volume ổn định, ghi trạng thái chạy thực tế. Không cập nhật catalog thành `active` khi container chưa healthy.
2. Xây image Pwn/Reverse chứa flagd và binary cùng volume cờ; chỉ bind flagd vào IP quản trị. Checker phải kết nối được từ VM checker; người chơi không được truy cập API này. Thử PUT/GET nhiều tick và khai thác từng binary.
3. Thiết kế Blockchain runtime từ RPC riêng của từng đội. Mỗi PUT phải tạo cờ/instance theo tick và trả locator; GET đọc đúng instance, CHECK kiểm tra RPC và contract; dọn dữ liệu hết hạn theo luật.
4. Thêm quy trình quản trị có thứ tự: import phiên bản bất biến → deploy mọi VM → health/checker thử → chọn checker ForcAD → kích hoạt khi round dừng. Nếu một VM lỗi, rollback toàn pool và giữ challenge ở trạng thái draft.
5. Chạy diễn tập trên pool thật: 4 đội rồi 10 đội, nhiều tick, khai thác đội khác, nộp flag, SLA/attack/defense/scoreboard, xóa và restore. Ghi bằng chứng cho từng bài trước khi gắn nhãn dùng được.

## Giới hạn xác minh

Máy này đã thấy bastion `10.32.8.175:22` phản hồi TCP. Chưa xác nhận đăng nhập SSH và quyền deploy trên VM. Lần Docker build thử runtime HTTP bị dừng trước khi hoàn thành, nên chưa có bằng chứng service chạy từ release mới. Tất cả package đã nhập trước đó là bất biến; sửa source không tự thay package trên admin hoặc VM. Cần đóng gói thành version mới.
