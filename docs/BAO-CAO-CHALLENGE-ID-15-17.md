# Checker theo challenge và tích hợp điểm, SLA (ID 15–17)

Ngày cập nhật: 08/12/2026. Phạm vi kiểm thử hiện tại là máy local; database ForcAD và VM CyberRange của cuộc thi chưa truy cập được.

## Đã triển khai

| ID | Trạng thái | Kết quả |
| --- | --- | --- |
| 15 | Finished (local) | Nạp checker từ gói challenge đã lưu trong catalog, xác minh SHA-256 của gói và checker, tạo release bất biến và launcher theo challenge. ForcAD đọc registry để đưa task mới vào lab Web/Pwn/Rev/Blockchain hoặc Crypto mà không phải thêm đường dẫn vào `lab_profile.py`. |
| 16 | Finished (local) | Mỗi PUT lưu định danh challenge, IP đội, tick, epoch cuộc thi, phiên bản và digest checker cùng MAC. GET dùng đúng bản checker của PUT dù bản đang active đã đổi; từ chối sửa IP, flag, tick, phiên bản hoặc locator. Secret nằm ngoài Git, quyền file 0600; locator không được chứa flag. |
| 17 | Finished (local integration) | Task động nối vào `Tasks`/`TeamTasks`, flag capture, battle audit, điểm và SLA. PostgreSQL tạm lập riêng đã xác nhận attacker +30, victim -30, flagpoint 2430/2370, tổng 243.0/213.3, trạng thái probe UP/DOWN và phạt SLA 0.01. CyberRange pool thật vẫn cần smoke test trước sự kiện. |

## Cách chuẩn bị local

1. Đảm bảo challenge đã được import vào catalog, có `manifest.checker.available=true` và checker entrypoint trong gói. Checker cần tuân thủ giao thức ForcAD: `check ip`, `put ip locator flag vuln`, `get ip locator flag vuln`; mã trả về UP là 101. Trên PUT, checker phải ghi JSON locator ra stderr và không đưa flag vào locator.
2. Tạo key riêng cho **mỗi phiên bản** trong file quyền 0600; chọn đúng port service trên VM. Không truyền key trực tiếp trên dòng lệnh.
3. Khi cuộc thi đã dừng, chạy:

   ```bash
   python3 ops/challenge_checker/cli.py --root platform/ForcAD-demo/checkers/dynamic --actor <admin-id> stage \
     --db <catalog.sqlite> --store <immutable-store> \
     --challenge web.sample --version 1.0.0 \
     --checker-key-file <secret-file-0600> --port 8080
   python3 ops/challenge_checker/cli.py --root platform/ForcAD-demo/checkers/dynamic --actor <admin-id> select \
     --db <catalog.sqlite> --challenge web.sample --version 1.0.0
   ```

4. Stage cũng cần `--actor <admin-id>` trước lệnh `stage`. Chuẩn bị lại round trong ForcAD để tạo task và `TeamTasks` trước khi start. Chỉ đổi active version khi round đã dừng; đổi phiên bản giữa tick có thể khiến `check` và `put` chạy khác bản. Để ngừng chọn challenge cho cuộc thi sau, chạy `select` không có `--version`; lệnh này cần `--db <catalog.sqlite> --challenge web.sample`. Release cũ vẫn giữ để GET flag lịch sử và phục hồi.
5. Stage checker **sau khi** deploy đúng phiên bản gói service tới các VM đội. CLI checker chỉ cài checker cho ForcAD; không khởi chạy service trên VM.

Các file runtime `private/`, `releases/`, `launchers/` và `registry.json` được `.gitignore`; backup riêng trước khi thay host. Không đưa key hoặc flag vào Git.

## Kiểm thử đã chạy

- `python3 -m unittest discover -s ops/challenge_checker -p 'test_*.py' -v`: 4/4 đạt. Bao gồm kiểm tra toàn vẹn gói, thực thi launcher, PUT/GET qua đổi phiên bản, từ chối sửa ngữ cảnh, cấu hình version bất biến.
- `docker exec forcad-demo-admin-api-1 python -m unittest tests.test_dynamic_checker_wiring tests.test_sla_scoring -v`: 4/4 đạt. Task động xuất hiện ở đúng lab; phép tính SLA/FlagPoints hiện tại vẫn đạt.
- `python3 -m py_compile` các file Python mới và `competition.py`: đạt.

PostgreSQL integration sau đó chạy thành công trong container tạm độc lập, không dùng dữ liệu giải thật. Nó xác nhận score, SLA, service status và audit event. VM CyberRange chưa kết nối nên production smoke test vẫn là bước triển khai, không phải tiêu chí thiếu của local ID 17.

## Bước kiểm thử trên hệ thống thật

Khi VPN và pool sẵn sàng: chạy một challenge có checker hoàn chỉnh trên từng VM; prepare round; đối chiếu `Flags`, `StolenFlags`, `TeamTasks`, `MekodataSLA`, battle log và scoreboard. Thử service DOWN trong một sub-check để kiểm tra mức trừ 0,01 SLA.
