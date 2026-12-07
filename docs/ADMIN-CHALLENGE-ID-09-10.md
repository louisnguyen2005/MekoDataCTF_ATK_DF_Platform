# Admin challenge: ID 09–10

## ID 09: nhập gói

Vào `/admin/challenges/import`, chọn gói gzip theo định dạng `meko-challenge-package-v1` và nhập đúng phiên bản trong manifest. Chỉ tài khoản admin được dùng trang này. Form multipart đi qua giới hạn dung lượng, CSRF và bộ kiểm định trước khi ghi vào kho.

Bộ kiểm định đối chiếu manifest nhúng với `manifest.json`, `config/deployment.json`, mã nguồn `service/`, trạng thái checker và entrypoint checker nếu được khai báo. Nó từ chối phiên bản trùng, ID thuộc service khác, challenge đang hoạt động hoặc đã lưu trữ. Gói hợp lệ chỉ được lưu **draft**; không triển khai lên VM/ForcAD. Mọi phiên bản lưu có SHA-256 và sự kiện `version_added`.

## ID 10: thao tác, tác động và kết quả theo VM

Trang chi tiết `/admin/challenges/:id` hiển thị trạng thái kho, các phiên bản, lịch sử, tác động dự kiến và bảng kết quả theo từng VM. Admin có thể lưu trữ draft và khôi phục phiên bản cụ thể về draft; cả hai thao tác cần CSRF và nhập lại ID. Gói bất biến vẫn ở kho khi lưu trữ. Challenge ở trạng thái active bị chặn lưu trữ để tránh đổi trạng thái kho khi VM còn chạy.

Danh sách VM lấy từ alias `team1`–`team10` trong `ops/pool154/management-config`, hoặc cấu hình `CHALLENGE_VM_TARGETS` / `CHALLENGE_VM_INVENTORY_FILE`. Mỗi thao tác admin lưu bản chụp kết quả riêng cho từng đích, gắn với sự kiện và thời điểm. Khi chỉ đổi kho local, kết quả được ghi chính xác là `not_attempted` / `local_catalog_only`; không báo VM thành công khi chưa gửi gói hay lệnh nào. ID 10 hoàn thành phần quản trị và báo cáo kết quả, còn kết nối SSH/đích và triển khai/gỡ/khôi phục trên VM thuộc ID 11–14.

CLI ID 11–14 hiện ghi các sự kiện `vm_apply`, `vm_remove`, `vm_restore`, `vm_rollback` và kết quả thực tế từng đích vào cùng bảng; trang admin hiển thị `success`, `failed`, `rolled_back` hoặc `rollback_failed`. Xem [hướng dẫn triển khai VM](HUONG-DAN-TRIEN-KHAI-CHALLENGE-VM-ID11-14.md).

## Kiểm thử local

Chạy trong thư mục `platform/MekoDataCTF_Website`:

```sh
node --test tests/challengeCatalog.test.js tests/challengeImport.test.js tests/challengeAdminHttp.test.js
```

Các bài kiểm thử kiểm tra gói hợp lệ/sai, phiên bản chọn, trùng phiên bản, CSRF, quyền admin, HTTP upload, archive/restore, chặn lưu trữ active và ba bản ghi VM trên mỗi thao tác. Đã kiểm định toàn bộ 45 gói đang lưu trong kho local và đọc đủ mười alias VM từ cấu hình pool. Chưa kiểm thử triển khai CyberRange vì không có kết nối VPN/VM trong lượt này.
