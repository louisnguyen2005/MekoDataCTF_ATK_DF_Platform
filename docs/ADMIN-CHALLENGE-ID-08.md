# ID 08 — Danh mục challenge trong admin (local)

Đường dẫn: `/admin/challenges`. Trang chỉ mở sau `requireAdmin`, hiển thị ID, tên, service, phiên bản được chọn, số phiên bản và trạng thái. Bộ lọc gồm từ khóa, service, trạng thái `draft`/`active`/`archived` và phiên bản có trong kho. Mỗi dòng mở trang chi tiết `/admin/challenges/:id` để xem các phiên bản, SHA-256, tình trạng checker và lịch sử thao tác. Các giá trị nhập được đưa vào truy vấn SQL tham số; EJS escape dữ liệu hiển thị.

Trạng thái catalog được lưu rõ ở cột `state`. Gói nhập từ thư viện là `draft`; archive chuyển sang `archived`; restore đưa về `draft`. Giá trị `active` đã được hỗ trợ trong truy vấn và giao diện để đợt kích hoạt sau dùng, nhưng trang này không tự kích hoạt challenge.

Kiểm tra local trong container Node 26 với DB tách biệt: nhập 45 gói, lọc Web được 10, tìm một ID/tên, lọc phiên bản được 45; đặt một bản ghi `active` và archive một bản ghi khác cho kết quả lọc 1 active, 1 archived, 43 draft. Hai trang EJS render thành công. Chưa kiểm thử trên website và pool thật; kiểm tra vận hành với tài khoản admin sẽ thực hiện khi có môi trường ngày mai.

Sau kiểm tra, công cụ nhập đã chạy trên DB website của máy local: 45 challenge và 45 phiên bản, tất cả ở trạng thái `draft`. Chưa có thao tác kích hoạt.

Các file chính: `routes/admin.js`, `controllers/adminController.js`, `services/challengeCatalog.js`, `views/admin/challenges.ejs`, `views/admin/challenge-detail.ejs`, `views/layouts/admin.ejs`, `public/css/admin.css`, `locales/vi.json`, `locales/en.json`.
