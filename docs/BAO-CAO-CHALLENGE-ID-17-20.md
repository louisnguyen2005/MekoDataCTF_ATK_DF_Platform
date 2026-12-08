# Hoàn thiện challenge động: ID 17–20

Ngày cập nhật: 08/12/2026. Các thao tác VM trong phần này dùng hai service container kiểm thử và một PostgreSQL mới, riêng biệt. Không sửa dữ liệu cuộc thi đang chạy.

## Kết quả

| ID | Trạng thái | Bằng chứng |
| --- | --- | --- |
| 17 | Finished (local integration) | Checker động được đăng ký vào đúng lab. Tích hợp PostgreSQL kiểm thử xác nhận health probe ghi trạng thái, SLA, capture flag được chấp nhận, attacker/victim score cập nhật đúng, và event có challenge ID. Unit scoring hiện có vẫn qua. |
| 18 | Finished (local) | Stage/select/deactivate checker yêu cầu ID admin; sự kiện ghi actor, action, version, digest, target, kết quả và thời gian. Nhật ký triển khai VM ghi kết quả từng đội; lỗi SSH chỉ lưu loại exception để không đưa flag/secret vào DB. Trang admin hiển thị actor và version cùng lịch sử. |
| 19 | Finished (local containment) | Gói giới hạn số file, dung lượng file/tổng dữ liệu, đường dẫn chuẩn hóa và Base64 hợp lệ. Checker chạy với environment tối thiểu, UID/GID riêng theo challenge, no-new-privileges, giới hạn CPU/RAM/file/process/file descriptors, timeout, giới hạn output, process group cleanup; key file 0600 và không ghi vào audit. |
| 20 | Finished (local migration sample) | Đóng gói `web.ssti.vault` và `crypto.rsa.broadcast` thành v1.0.0. Checker cũ được giữ nguyên byte, mỗi gói có SHA-256 và khai báo đường dẫn dữ liệu giữ lại. Thử import cả 0.1.0 lẫn 1.0.0: catalog vẫn giữ bản chọn cũ và đọc nguyên gói của cả hai phiên bản. |

## Kiểm thử

- Dynamic checker: 6 unit test; thêm 1 HTTP integration test Web/Crypto chạy với service containers thật, thử health/check, put/get ở hai tick và get lại flag tick cũ.
- ForcAD: 5 test cho wiring, scoring/SLA và PostgreSQL integration trong schema riêng; đã kiểm tra flag capture, trạng thái UP/DOWN, phạt SLA 0.01, cột FlagPoints, attack, defense và tổng điểm.
- Challenge deployment: 11 test, gồm apply/remove/restore/rollback, lỗi một VM, rollback cả pool, SSH host key và kiểm tra log không lộ flag/key.
- Website: 7 test về import, lưu trữ/khôi phục, CSRF và tương thích version.
- Python compile, Node package decode/import và SHA-256 của cả hai gói mẫu.

## Gói mẫu và triển khai

Gói được tạo tại `outputs/challenge-samples/`:

| Challenge | Version | SHA-256 |
| --- | --- | --- |
| `web.ssti.vault` | 1.0.0 | `adfd7a9ed526d33df6fb9aec460d7c449e7ebfe1dce4774548e507492c71e3c0` |
| `crypto.rsa.broadcast` | 1.0.0 | `b4e6307627cf9bce1a7be6490b08c0acc6ba7b10f054e341a68629860759695b` |

Đây là artifacts không chứa khóa/checker secret; việc tạo chúng không import vào catalog đang chạy hoặc triển khai VM. Import và stage tiếp tục cần thao tác từ admin theo đúng guide ID11–14 và ID15–16. Checker được chọn cho ForcAD cần khớp service đang chạy trên VM và port cấu hình.

Các kiểm thử dùng fake flag và database tạm lập. Chưa kết nối CyberRange/pool thật; ID 17 được hoàn tất theo phạm vi local integration. Trước cuộc thi, admin vẫn cần chạy smoke test trên pool mục tiêu và xác nhận các VM có đúng service/version đã chọn.
