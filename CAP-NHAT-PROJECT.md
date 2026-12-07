# Cập nhật MekoDataCTF Attack–Defense

Tài liệu tóm tắt các hạng mục đã phát triển trong workspace so với phiên bản ban đầu; trạng thái triển khai trên pool thật được nêu riêng bên dưới.

## Scoreboard và thao trường

- Scoreboard 3D hiển thị phi thuyền theo đội đang hoạt động, hỗ trợ tối đa 10 đội, mặc định 4 đội. Các tàu có chuyển động, hiệu ứng bắn và hiệu ứng SLA từ boss; tỷ lệ sân điều chỉnh theo số đội.
- Tín hiệu capture và kết quả checker được nối với hiệu ứng trong giao diện. Bộ kiểm thử cục bộ kiểm tra capture làm tàu bắn và lượt SLA hoàn tất làm boss bắn.
- Các thao tác thêm/ngừng đội nằm trong quản trị ForcAD. Giới hạn 10 đội được kiểm tra ở backend; ngừng đội giữ lịch sử và thu hồi token nộp flag.

## Các bài và bộ chấm

- Full Rounds gồm Web, Crypto, Pwn, Rev và smart contract; xây dựng flag store, checker và các luồng đặt/lấy cờ theo tick.
- Web có các hướng CSRF, path traversal, JWT và backup. Crypto có Curveball, Padding Oracle nhiều lớp và RSA Broadcast; Pwn có Veighty Machinery và Treasury; Rev có String Cheese nhiều lớp; Blockchain có FlagVault.
- Đã bổ sung kiểm thử scoring SLA, capture, transport checker và luồng flag. Điểm flag gốc hiện là 2400 theo cấu hình.

## Vận hành và khôi phục

- Bổ sung công cụ khởi động, bridge quản trị, hệ thống lưu phiên bản source và khôi phục theo dịch vụ, có mirror trên checker khi được triển khai.
- Hướng dẫn vận hành và khôi phục: `HUONG-DAN-CAI-DAT-VA-SU-DUNG-KHOI-PHUC-DICH-VU-TEAM.md` trong workspace.
- Website bổ sung kiểm soát tải, bảo vệ upload bằng ClamAV và luồng báo cáo sự cố.

## Kết quả kiểm tra cục bộ ngày 07/12/2026

Website 35/35, ForcAD backend 24/24, Crypto 2/2, Pwn/Rev 5/5, Flag store 1/1 và Foundry 2/2. Anvil cục bộ xác nhận khai thác reentrancy của FlagVault. Đây là kết quả kiểm thử cô lập, không đại diện cho nghiệm thu pool thật hoặc kiểm thử tải quy mô lớn.

## Phần còn lại

- Pool154 chưa kiểm tra lại được do bastion SSH timeout khi không có VPN. Chưa nghiệm thu luồng check/put/get và chấm điểm trực tiếp trên các VM.
- Thao tác thêm/ngừng đội hiện cập nhật roster ForcAD; chưa tự cấp hoặc bật/tắt dịch vụ VM CyberRange. Bộ khôi phục mới chưa được triển khai và nghiệm thu trên pool154.
- Blockchain RPC/observer cần tích hợp và nghiệm thu trong hệ thống thi. Cần kiểm thử tải với số đội và lưu lượng thực tế.
