# Meko Boutique

Ứng dụng Flask của đội dùng HTTP. Trong Ansible, Waitress phục vụ ứng dụng ở `127.0.0.1:8080` và Apache chuyển tiếp yêu cầu từ cổng `80`.

## Cài dependencies

```bash
python3 -m pip install -r requirements.txt
```

## Chạy app

```bash
TEAM_ID=team1 MEKO_DATA=/var/lib/meko-boutique HOST=127.0.0.1 PORT=8080 MEKO_STAFF_PASSWORD='<staff-password>' python3 app.py
```

`lifecycle.py` nằm cùng thư mục với `app.py` vì các controller import mô-đun này.

Vòng Web đang bật bốn checker: `csrf`, `path_traversal`, `jwt`, `backup`. `idor` và `sqli` không còn là task trong hồ sơ thi. Bài CSRF cố ý để `/account/update` nhận POST theo phiên đăng nhập mà không yêu cầu token hoặc kiểm tra nguồn yêu cầu. Checker gửi cập nhật cùng origin và đọc lại hồ sơ; vì vậy đội có thể thêm bảo vệ CSRF mà vẫn giữ checker hoạt động nếu form cung cấp token.

Flag Path Traversal được đặt trong ghi chú riêng của bộ phối và trỏ qua alias động `simulation/private/current.json`; đường dẫn xem trước chỉ chấp nhận tệp nằm trong vùng `simulation`. Flag JWT nằm trong ưu đãi C-Nocturne; flag Backup nằm trong bản xuất đối soát `operations.sql`.
