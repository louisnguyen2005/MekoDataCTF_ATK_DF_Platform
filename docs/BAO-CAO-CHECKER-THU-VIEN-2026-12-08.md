# Kiểm tra checker thư viện challenge — 08/12/2026

## Kết quả

Kiểm thử trong container Docker cách ly `--network none`, dùng mã nguồn hiện tại và các image `meko-id20-web-sample` và `meko-id20-crypto-sample`. Mỗi bài khởi chạy riêng, gọi checker CHECK, PUT hai cờ của hai tick, GET từng cờ và GET lại cờ của tick trước. Kết quả: 10/10 Web và 10/10 Crypto đạt các bước này.

- Checker Web đã bổ sung kiểm tra thao tác công khai theo từng bài, ngoài `/health`.
- Đã sửa lỗi `/public` của `crypto.lcg.predict` truyền bytes vào hàm cần chuỗi.
- Chạy lại bằng `docker run --rm --network none -v "$PWD/labs/challenge_library:/library:ro" --entrypoint python meko-id20-web-sample:latest /library/test_http_variants.py web` và thay `web` bằng `crypto` ở tên image và tham số để chạy Crypto.

## Còn thiếu trước khi dùng trong kỳ thi

- Kết quả trên kiểm tra checker và lưu cờ; chưa xác nhận đường khai thác, bản vá, SLA, scoring, đăng ký ForcAD hoặc chạy trên VM thật cho 20 bài.
- 10 Pwn, 10 Reverse và 5 Blockchain chưa có checker riêng được xác nhận CHECK/PUT/GET. Blockchain còn thiếu triển khai RPC và theo dõi chain.
- Agent triển khai hiện chỉ quản lý file release, chưa khởi chạy service; chưa có kết quả triển khai catalog lên VM. Thêm gói vào catalog chưa đồng nghĩa với sử dụng ngay.
- Service Web/Crypto cho phép checker đọc cờ tick trước nhưng đường chơi dùng cờ mới nhất; cần kiểm thử và thiết kế lại thời hạn cờ nếu luật cho phép nộp cờ cũ.
- Các thay đổi mã nguồn chưa tự cập nhật những package bất biến đã import; cần tạo version mới, triển khai và kiểm thử tích hợp trước khi chọn dùng.

## Cập nhật tiếp theo

- Thêm checker ForcAD kiểu TCP cho 10 Pwn và 10 Reverse; cả hai dùng dịch vụ phụ `tcp_flagd.py` để PUT cờ vào `/flag.txt` và GET lại theo locator.
- Đã chạy thử adapter TCP với flagd cục bộ: CHECK, PUT, xác nhận `/flag.txt` đổi sang cờ mới, GET đều trả UP.
- Đã biên dịch thành công toàn bộ mã C thường và 5 biến thể Pwn/Reverse round 3 bằng GCC.
- Sửa `uaf_archivist`: không còn in cờ bằng lệnh xem note trước khi free; đường lộ cờ chỉ còn qua use-after-free.
- Những checker TCP và flagd chưa được cài vào VM hoặc ForcAD. `tcp_flagd` phải chỉ nghe trên mạng quản trị, không được mở cho đội chơi.
- Blockchain vẫn thiếu checker/deployer/chain monitor. Tất cả nhóm vẫn cần kiểm thử khai thác và bản vá trước khi đánh dấu sẵn sàng thi.

## Runtime HTTP đang phát triển

`ops/challenge_deploy/runtime.py` bổ sung bước build và chạy thủ công cho gói Web/Crypto đã lưu, kiểm tra nội dung release với archive, tạo container có giới hạn tài nguyên và kiểm tra `/health`. Kết nối TCP tới bastion pool 154 có phản hồi.

Kiểm thử local chưa hoàn tất: lần đầu bị lỗi quyền đổi chủ thư mục, đã chuyển sang Docker volume; lần chạy lại dừng trong lúc Docker build nên chưa xác nhận service hoạt động. Runtime chưa được nối vào nút admin, agent SSH hoặc ForcAD, chưa hỗ trợ rollback container, Pwn/Reverse hoặc Blockchain, và chưa triển khai lên VM thật. Không dùng runtime này cho kỳ thi cho đến khi hoàn thiện và kiểm thử đầy đủ.
