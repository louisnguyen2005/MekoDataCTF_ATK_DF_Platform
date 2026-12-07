# Web SQL lab: ba biến thể độc lập

| ID đề xuất | Mode | Độ khó dự kiến | Route |
|---|---|---|---|
| web.sqli.catalog | catalog | Cơ bản | /challenges/catalog/search |
| web.sqli.archive | archive | Trung bình | /challenges/archive/search |
| web.sqli.ledger | ledger | Trung bình | /challenges/ledger/search |
| web.xss.announcement | xss | Cơ bản | /challenges/xss/render |
| web.idor.profile | idor | Cơ bản | /challenges/idor/profiles/{id} |

Mỗi biến thể dùng một process/container, cơ sở dữ liệu và khóa checker riêng trên từng VM đội. `CHECKER_KEY` phải ngẫu nhiên, ít nhất 24 ký tự và được cấp riêng cho checker tương ứng. `CHALLENGE_MODE` chọn biến thể; `PORT` và `CHALLENGE_DB` tùy cấu hình. Lưu `/data` trên volume riêng, giữ flag cũ theo chính sách tick. Không dùng khóa mẫu khi tổ chức thi.

Checker `checker.py` thực hiện `check`, `put`, `get` theo giao thức CLI ForcAD. Checker không dựa vào lỗ hổng, nên các bản vá đúng vẫn có thể giữ service UP. Endpoint ghi/đọc chính thống yêu cầu khóa checker; nên chỉ mở endpoint này cho mạng checker bằng proxy hoặc firewall. Các route khai thác cố ý chứa SQLi, reflected XSS và IDOR để đội vá trong môi trường A/D được cô lập.

Đây là ba biến thể dùng chung implementation, chưa đăng ký vào ForcAD, chưa có manifest chuẩn triển khai hoặc workflow nhập kho. Độ khó là dự kiến, cần kiểm định độc lập trước khi dùng thi. Không công bố tài liệu này cho đội thi vì mô tả lỗ hổng.
