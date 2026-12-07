# Thiết kế quản lý challenge tái sử dụng

## 01. Hiện trạng kiểm kê từ mã nguồn

Có **5 nhóm service/challenge** trong `labs/full_rounds`, trong đó 4 nhóm có cấu hình checker trong hai profile và Blockchain còn dang dở. Đây là kiểm kê mã nguồn, chưa xác nhận VM đang chạy vì chưa khảo sát được CyberRange qua VPN.

| Nhóm | Challenge trong profile | Cổng VM | Hiện trạng trong mã |
|---|---|---|---|
| Web | csrf, path_traversal, jwt, backup | 80 | Bốn task trong `lab.json`, dùng checker web chung |
| Pwn | veighty_machinery, treasury | 31337, 31338 | Container riêng, agent ghi flag, checker qua gateway |
| Reverse | string_cheese | 31339 | Container riêng, checker giải các lớp và đọc flag |
| Crypto | curveball, padding_oracle, rsa_broadcast | 9011–9013 | Profile round 2 và checker riêng |
| Blockchain | FlagVault | Chưa quy định | Có mã Solidity; thiếu chain riêng, observer flag và checker ForcAD |

Nguồn đối chiếu: `labs/full_rounds/lab.json`, `round2/lab.json`, `challenges/compose.yml`, `challenges/README.md`, `checker/forcad.py`. Profile có 10 địa chỉ đội; cấu hình mặc định số đội hoạt động được quản lý riêng trong ForcAD. Cổng là cấu hình, không chứng minh đang mở. Các task web, pwn/rev và crypto được khai báo tĩnh; web checker ánh xạ task tới lớp trong `meko_checker.py`. Các bước sau cần thay ánh xạ tĩnh bằng registry và adapter, không thể coi việc thêm manifest là đã chạy được.

## 02. Vòng đời và ranh giới thay đổi

Phiên bản gói bất biến theo `challenge_id + version + digest`. Vòng đời: `draft → validated → staged → active → archived`; lỗi kiểm định trở về draft. Archive giữ gói và cấu hình; restore tạo một lần triển khai mới từ phiên bản đã lưu. Không xóa lịch sử điểm hoặc flag cũ khi archive. Chỉ kích hoạt hoặc gỡ khi giải dừng và các checker đang chạy đã hoàn tất; thay đổi giữa tick cần một cơ chế đồng bộ tick riêng và chưa được hỗ trợ trong thiết kế này.

Admin nhập gói → kiểm định manifest và thử checker trong môi trường riêng → chọn pool/VM → xem kế hoạch thay đổi → lưu bản cấu hình/backup cần thiết → triển khai theo từng VM → kiểm tra sức khỏe và put/get thử trên môi trường staging → đăng ký checker và kích hoạt → công bố kết quả từng VM. Một VM lỗi làm đợt triển khai ở trạng thái `partial`; không tự báo thành công toàn pool. Rollback đưa cấu hình và phiên bản trước về từng VM; dữ liệu do đội thay đổi phải có chính sách backup/khôi phục riêng, không ghi đè bản vá mà không cảnh báo. Khôi phục challenge cũ không khôi phục flag cũ thành flag hợp lệ.

## 03. Gói challenge v1

Gói là archive có `manifest.json`, thư mục `service/`, `checker/` và tài liệu vận hành. Gói chứa mã/binary và cấu hình cần thiết; secret được tham chiếu theo tên, cấp riêng cho từng môi trường và không nằm trong manifest. Registry lưu digest SHA-256 của gói, schema version và lịch sử phát hành. Nhập gói phải từ chối đường dẫn tuyệt đối, `..`, symlink thoát thư mục, kích thước vượt hạn mức, trùng ID/route/port, dependency không hỗ trợ và file không thuộc gói.

Ví dụ minh họa (đây là hợp đồng thiết kế, chưa phải trình nạp chạy thật):

```json
{
  "schema_version": 1,
  "id": "web.sqli.catalog",
  "version": "1.0.0",
  "name": "Catalog SQLi",
  "category": "web",
  "service_id": "boutique",
  "runtime": {"kind": "container", "artifact": "service/image.tar", "internal_port": 8080},
  "attachment": {"kind": "http_prefix", "prefix": "/challenges/catalog/"},
  "checker": {"protocol": "forcad-cli-v1", "entrypoint": "checker/main.py", "timeout_seconds": 30},
  "flag": {"storage": "service", "retention_ticks": 2},
  "secrets": ["checker_credential"],
  "limits": {"memory_mb": 128, "cpu": 0.5, "pids": 64}
}
```

`id` và version xác định challenge, không suy ra ID từ tên lỗ hổng; nhiều SQLi có thể cùng tồn tại với ID, route, dữ liệu và checker khác nhau. Gói phải tự khai báo migration, tương thích runtime và phương án gỡ. Các giới hạn trong ví dụ chỉ minh họa, cần xác định theo từng bài trước triển khai.

## 04. Hợp đồng checker

Adapter v1 giữ đúng giao thức ForcAD hiện có: `check <ip>`, `put <ip> <flag_id> <flag> <vuln>`, `get <ip> <private_flag_data> <flag> <vuln>`. Với `put`, stdout là thông tin công khai nếu cần và stderr là locator riêng để ForcAD chuyển lại cho `get`; các action khác dùng stdout thông báo công khai và stderr chẩn đoán riêng. Không ghi flag, bí mật hoặc locator riêng vào log công khai. Trạng thái: UP=101, CORRUPT=102, MUMBLE=103, DOWN=104, CHECK_FAILED=110. Timeout và lỗi thực thi phải phân biệt với lỗi service.

`check` kiểm tra chức năng hợp lệ của service; `put` tạo dữ liệu hợp lệ và trả locator; `get` dùng locator để đọc và so sánh flag chính xác. Checker không yêu cầu lỗ hổng còn tồn tại, cho phép đội vá. Lưu liên hệ đội, challenge, phiên bản, tick và locator trong bộ chấm; các phiên bản checker đã đặt flag phải tiếp tục xử lý `get` của flag còn hạn, kể cả khi phiên bản mới được chuẩn bị. Chưa có bộ nạp động, cô lập, chính sách timeout và đăng ký ForcAD mới: các mục này thuộc ID 15–17.

## 05. Gắn challenge vào service dùng chung

Registry ánh xạ `service_id → challenge_id/version → attachment`. Web dùng prefix route riêng và namespace dữ liệu riêng; service độc lập dùng cổng riêng qua gateway. Challenge cùng loại được phép có độ khó, route, nơi chứa flag và checker riêng. Trước khi kích hoạt phải phát hiện xung đột route, cổng, schema dữ liệu, dependency và quyền truy cập. Không để checker khác đọc dữ liệu riêng bằng đường dẫn chung; secret và state tách theo challenge và đội.

Với service web hiện tại, một adapter host cần cung cấp cơ chế mount module hoặc reverse proxy dưới prefix, và migration/rollback theo namespace. Đường đọc flag hợp lệ thuộc riêng challenge; lỗ hổng khai thác có thể thay đổi, nhưng checker phải đi theo luồng hợp lệ, không khai thác lỗ hổng. Mỗi VM phải nhận cùng phiên bản gói và checker tương ứng. Việc hỗ trợ module mới thực sự vẫn cần triển khai registry, host, kiểm định, SSH và orchestration trong các ID tiếp theo; tài liệu này không tuyên bố tính năng đã hoạt động.

## Danh mục challenge bổ sung

Trong `labs/challenge_library` hiện có 45 ứng viên được tạo qua hai lượt mở rộng, cùng 6 prototype trước đó. Công cụ nhập đã lưu 45 ứng viên mới vào SQLite dưới dạng gói draft có phiên bản; kiểm tra archive/restore bản được chọn đã qua trên DB tách biệt. Chi tiết ở `docs/KHO-CHALLENGE-ID-06-07.md`. Chưa biến thể nào được đăng ký vào profile ForcAD hoặc triển khai trên pool. Nguồn SniperOJ ghi nhận 35 thư mục ứng viên, phân nhóm tại `docs/NGUON-THAM-KHAO-CHALLENGE.md`; không sao chép do chưa xác minh license.
