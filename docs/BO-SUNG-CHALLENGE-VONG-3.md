# Bổ sung challenge vòng 3 — 2026-12-07

## Kết quả

Lượt này thêm **22 bài** vào `labs/challenge_library`: Web 5, Crypto 5, Pwn 5, Reverse 5 và Blockchain 2. Kho tự xây hiện có 45 ứng viên mới từ hai lượt, ngoài các bài gốc trong `labs/full_rounds`. Danh sách máy đọc được nằm trong `labs/challenge_library/catalog.json`.

| Service | ID mới | Kỹ thuật |
|---|---|---|
| Web | `web.debug.config` | Cấu hình debug lộ dữ liệu |
| Web | `web.reset.predictable` | Token đặt lại dự đoán được |
| Web | `web.import.unsigned` | Tin dữ liệu import không có chữ ký |
| Web | `web.exception.failopen` | Ngoại lệ làm kiểm tra quyền mở |
| Web | `web.header.trust` | Tin địa chỉ client từ header tự khai |
| Crypto | `crypto.rsa.shared-prime` | GCD hai modulus dùng chung prime |
| Crypto | `crypto.rsa.common-modulus` | Hai exponent trên cùng modulus |
| Crypto | `crypto.rsa.close-primes` | Phân tích Fermat cho prime gần nhau |
| Crypto | `crypto.dh.small-exponent` | Brute-force exponent Diffie–Hellman 16 bit |
| Crypto | `crypto.hash.truncated-mac` | MAC rút còn 8 bit |
| Pwn | `pwn.signed-debit` | Số âm làm sai phép trừ unsigned |
| Pwn | `pwn.heap-note-overflow` | Tràn buffer heap sang trường quyền |
| Pwn | `pwn.off-by-one-packet` | Ghi thừa một byte |
| Pwn | `pwn.relative-read-vault` | Đọc lệch tương đối vào vùng bí mật |
| Pwn | `pwn.union-badge` | Nhầm kiểu dữ liệu trong union |
| Reverse | `rev.rotate.falcon` | Bit rotation |
| Reverse | `rev.hash.astra` | Khôi phục chuỗi qua hash |
| Reverse | `rev.permutation.orbit` | Hoán vị vị trí byte |
| Reverse | `rev.vm.comet` | Máy ảo ba lệnh |
| Reverse | `rev.arithmetic.nebula` | Biến đổi số học theo vị trí |
| Blockchain | `blockchain.delegate-vault` | Smart contract delegatecall ghi đè owner |
| Blockchain | `blockchain.bridge-replay` | Contract kết hợp HTTP relayer, chữ ký thiếu domain |

## Nguồn tham khảo

- [OWASP Top 10:2025](https://top10.owasp.org/2025/0x00_2025-Introduction/) để chọn các nhánh lỗi Web khác nhau: cấu hình, xác thực, toàn vẹn dữ liệu, xử lý ngoại lệ và kiểm soát truy cập.
- [CryptoHack Challenges](https://cryptohack.org/challenges/) để cân đối chủ đề RSA, Diffie–Hellman và Hash Functions. Mã bài được tự viết.
- [OpenZeppelin Ethernaut](https://github.com/OpenZeppelin/ethernaut) để tham khảo cấu trúc một bài smart contract độc lập. Mã bài được tự viết.
- [SniperOJ Attack–Defense Challenges](https://github.com/SniperOJ/Attack-Defense-Challenges) để tham khảo hình thức A/D; không sao chép mã vì giấy phép repo chưa được xác nhận.

## Trạng thái và giới hạn

Web/Crypto có service cùng checker CLI dạng `check/put/get`; Pwn/Reverse có mã C và Dockerfile chọn biến thể; Blockchain có Solidity và một relayer Python. Kiểm tra tĩnh đã qua cho Python, JSON và mười biến thể C. Không có `forge` trên máy này nên chưa build Solidity. Chưa có kiểm thử tấn công, bản vá và khả năng chịu tải cho từng bài. Không bài mới nào đã được gắn vào ForcAD, admin catalog hoặc VM của pool.

**ID 6 và 7: Đang làm.** Số lượng bài và kho mã đã được mở rộng, nhưng tiêu chí quản trị challenge động, triển khai vào VM, checker per-tick và kiểm thử vòng đời add/archive/restore chưa hoàn thành. Chỉ đánh `Finished` sau khi các luồng đó chạy được từ admin qua ForcAD đến team VM và được kiểm thử trên staging.
