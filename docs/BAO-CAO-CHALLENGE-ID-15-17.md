# Checker theo challenge và tích hợp điểm, SLA (ID 15–17)

Ngày cập nhật: 08/12/2026. Phạm vi kiểm thử hiện tại là máy local; database ForcAD và VM CyberRange của cuộc thi chưa truy cập được.

## Đã triển khai

| ID | Trạng thái | Kết quả |
| --- | --- | --- |
| 15 | Finished (local) | Nạp checker từ gói challenge đã lưu trong catalog, xác minh SHA-256 của gói và checker, tạo release bất biến và launcher theo challenge. ForcAD đọc registry để đưa task mới vào lab Web/Pwn/Rev/Blockchain hoặc Crypto mà không phải thêm đường dẫn vào `lab_profile.py`. |
| 16 | Finished (local) | Mỗi PUT lưu định danh challenge, IP đội, tick, epoch cuộc thi, phiên bản và digest checker cùng MAC. GET dùng đúng bản checker của PUT dù bản đang active đã đổi; từ chối sửa IP, flag, tick, phiên bản hoặc locator. Secret nằm ngoài Git, quyền file 0600; locator không được chứa flag. |
| 17 | Đang làm | Task động đã nối vào đăng ký `Tasks`/`TeamTasks`, danh sách checker active, phép lọc flag để tính điểm, health probe và SLA chung của ForcAD. Kiểm thử wiring và unit scoring đạt; chưa đối soát bằng PostgreSQL và VM thật nên chưa đánh Finished. |

## Cách chuẩn bị local

1. Đảm bảo challenge đã được import vào catalog, có `manifest.checker.available=true` và checker entrypoint trong gói. Checker cần tuân thủ giao thức ForcAD: `check ip`, `put ip locator flag vuln`, `get ip locator flag vuln`; mã trả về UP là 101. Trên PUT, checker phải ghi JSON locator ra stderr và không đưa flag vào locator.
2. Tạo key riêng cho **mỗi phiên bản** trong file quyền 0600; chọn đúng port service trên VM. Không truyền key trực tiếp trên dòng lệnh.
3. Khi cuộc thi đã dừng, chạy:

   ```bash
   python3 ops/challenge_checker/cli.py --root platform/ForcAD-demo/checkers/dynamic stage \
     --db <catalog.sqlite> --store <immutable-store> \
     --challenge web.sample --version 1.0.0 \
     --checker-key-file <secret-file-0600> --port 8080
   python3 ops/challenge_checker/cli.py --root platform/ForcAD-demo/checkers/dynamic select \
     --challenge web.sample --version 1.0.0
   ```

4. Chuẩn bị lại round trong ForcAD để tạo task và `TeamTasks` trước khi start. Chỉ đổi active version khi round đã dừng; đổi phiên bản giữa tick có thể khiến `check` và `put` chạy khác bản. Để ngừng chọn challenge cho cuộc thi sau, chạy `select --challenge web.sample` (không có `--version`). Release cũ vẫn giữ để GET flag lịch sử và phục hồi.
5. Stage checker **sau khi** deploy đúng phiên bản gói service tới các VM đội. CLI checker chỉ cài checker cho ForcAD; không khởi chạy service trên VM.

Các file runtime `private/`, `releases/`, `launchers/` và `registry.json` được `.gitignore`; backup riêng trước khi thay host. Không đưa key hoặc flag vào Git.

## Kiểm thử đã chạy

- `python3 -m unittest discover -s ops/challenge_checker -p 'test_*.py' -v`: 4/4 đạt. Bao gồm kiểm tra toàn vẹn gói, thực thi launcher, PUT/GET qua đổi phiên bản, từ chối sửa ngữ cảnh, cấu hình version bất biến.
- `docker exec forcad-demo-admin-api-1 python -m unittest tests.test_dynamic_checker_wiring tests.test_sla_scoring -v`: 4/4 đạt. Task động xuất hiện ở đúng lab; phép tính SLA/FlagPoints hiện tại vẫn đạt.
- `python3 -m py_compile` các file Python mới và `competition.py`: đạt.

Lệnh đọc trạng thái ForcAD trong container không kết nối được PostgreSQL: `could not translate host name "postgres" to address`. Do đó chưa chạy PUT/GET thật với VM đội, chưa đo event điểm, trạng thái service, SLA trên scoreboard. Đây là tiêu chí còn lại của ID 17, không nên coi ID 17 đã hoàn tất.

## Bước kiểm thử trên hệ thống thật

Khi VPN, PostgreSQL và các VM sẵn sàng: chạy một challenge có checker hoàn chỉnh trên từng VM; prepare round; thử CHECK/PUT/GET ở hai tick và qua một lần đổi version giữa hai cuộc thi; nộp flag từ đội khác; đối chiếu `Flags`, `StolenFlags`, `TeamTasks`, `MekodataSLA`, battle log và scoreboard. Thử service DOWN trong một sub-check để kiểm tra mức trừ 0,01 SLA. Sau khi toàn bộ kết quả khớp mới đổi ID 17 sang Finished.
