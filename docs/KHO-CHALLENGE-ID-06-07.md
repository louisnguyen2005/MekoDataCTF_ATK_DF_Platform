# Kho challenge có phiên bản — ID 06 và 07

## Phạm vi đã hoàn thành

ID 06 lưu challenge, service, phiên bản, manifest, SHA-256 của gói và lịch sử thao tác trong SQLite. `scripts/import-challenge-library.js` tạo gói draft từ `labs/challenge_library/catalog.json`; chạy lại không tạo phiên bản trùng. Mỗi gói chứa source, `manifest.json`, `config/deployment.json` và trạng thái checker. Với Web/Crypto, gói còn chứa `checker/checker.py`.

ID 07 cho phép archive mềm và restore **phiên bản được chỉ định**. Bản archive vẫn giữ mọi phiên bản và file gói; restore kiểm tra SHA-256 trước khi đổi trạng thái, chọn lại `selected_version`, và ghi sự kiện có actor, version, digest. Có thể tải đúng byte cấu hình và checker của bản đã chọn. Những gói chưa có checker vận hành mang `checker/status.json` với `available=false`; kho không tự coi chúng là challenge đang chạy.

Các file chính:

- `platform/MekoDataCTF_Website/services/challengeCatalog.js`: schema và thao tác catalog/archive/restore.
- `platform/MekoDataCTF_Website/services/challengePackage.js`: định dạng gói nén, kiểm tra đường dẫn và giới hạn kích thước.
- `platform/MekoDataCTF_Website/scripts/import-challenge-library.js`: nhập 45 ứng viên ở trạng thái draft.

## Xác minh

Kiểm tra trong container Node 26 với DB và thư mục gói riêng ở `/tmp`, không dùng DB cuộc thi:

| Luồng | Kết quả |
|---|---|
| Nhập 45 ứng viên | `added=45`; lần nhập lại `added=0`, `existing=45` |
| Lưu phiên bản mới | Bản `0.2.0` được lưu, bản đang chọn vẫn là `0.1.0` |
| Archive | Challenge ẩn khỏi danh sách hoạt động; gói và lịch sử vẫn còn |
| Restore bản 0.2.0 rồi 0.1.0 | `selected_version` đúng; byte cấu hình và checker khớp bản chọn |
| Sửa byte gói trong kho | `getVersion` và `restore` từ chối vì kiểm tra hash thất bại |

## Ranh giới với các ID tiếp theo

Kho hiện là API nội bộ và công cụ nhập dòng lệnh. Giao diện danh sách/tìm kiếm thuộc ID 08; tải gói và kiểm định qua admin thuộc ID 09; thao tác thêm/gỡ/archive/restore có xem tác động thuộc ID 10. Triển khai hoặc gỡ trên VM thuộc ID 11–14. Nạp checker vào ForcAD và xử lý flag nhiều tick thuộc ID 15–17. Hoàn thành ID 06–07 không đồng nghĩa các challenge mới đã hoạt động trong pool.
