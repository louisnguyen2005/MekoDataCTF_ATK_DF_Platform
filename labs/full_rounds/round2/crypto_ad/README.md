# Meko Crypto

Ứng dụng TCP line-JSON cung cấp ba thử thách, mỗi thử thách chạy thành một dịch vụ riêng.

| Thử thách | Cổng mặc định |
| --- | ---: |
| Curveball | 9011 |
| Padding Oracle | 9012 |
| RSA Broadcast | 9013 |

## Cài dependencies

```bash
python3 -m pip install -r requirements.txt
```

## Chạy dịch vụ

Tạo cấu hình riêng của đội với `team`, `data_dir`, `patched` và `admin_token`, sau đó chạy mỗi dịch vụ bằng cùng tệp cấu hình:

```bash
python3 service.py --service curveball --config /etc/meko-crypto/service.json --host 10.90.0.11
python3 service.py --service padding_oracle --config /etc/meko-crypto/service.json --host 10.90.0.11
python3 service.py --service rsa_broadcast --config /etc/meko-crypto/service.json --host 10.90.0.11
```

Ansible tạo cấu hình và systemd units riêng cho từng VM đội.

## Bài đã đổi

- `ecdsa_nonce` đã được thay khỏi danh sách task bằng `rsa_broadcast` trên cổng 9013. Thư viện `ecdsa` vẫn là phụ thuộc toán học cho chữ ký ECC của Curveball; không còn challenge ECDSA nonce.
- Curveball giữ lỗi tham số đường cong do client cung cấp. Khai thác tạo chữ ký admin trên generator do người chơi chọn, đổi chữ ký đó lấy ticket có phạm vi một record, rồi redeem ticket tại vault để lấy flag. Endpoint certificate không trả flag.
- Padding Oracle có hai lớp: giải CBC padding oracle để khôi phục manifest; parse salt và ciphertext trong manifest, sau đó dùng KDF gắn với record để giải lớp XOR thứ hai. Checker vẫn chỉ dùng thao tác document hợp lệ và kiểm tra vòng đời flag.
- Nhiều lớp làm tăng số bước phân tích, nhưng không thể bảo đảm challenge “chống AI”; mục tiêu chấm điểm vẫn là cùng một lời giải có thể tự động hóa và tái lập.
