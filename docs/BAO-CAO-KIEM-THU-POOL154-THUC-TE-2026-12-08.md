# Báo cáo kiểm thử pool 154 trên CyberRange — 08/12/2026

## Phạm vi và trạng thái bàn giao

- Pool CyberRange: `154`, sandbox `4129a009-7308-4f23-ad0c-419fad67ca40`. VM checker và 4 VM đội đang active (`team1`–`team4`, `10.90.0.11`–`10.90.0.14`) đã được truy cập qua bastion `10.32.8.175` bằng SSH và host key đã ghim. Pool có 10 VM đội, nhưng 6 đội còn lại chưa active trong ForcAD.
- Đang chạy: ForcAD (PostgreSQL, Redis, RabbitMQ, ticker, worker, API, nginx), Website, scoreboard và battlefield; các service Web, Pwn/Rev, Crypto trên 4 VM đội; nginx Web proxy trên cổng 80 của 4 VM; hai host collector RPC cho Web/Pwn/Rev và Crypto.
- URL để xem từ máy trong mạng hiện tại: [Scoreboard](http://10.10.41.150:3001/), [Battlefield](http://10.10.41.150:3002/), [Website/Admin](http://10.10.41.150:3000/). ForcAD backend chỉ bind loopback tại `127.0.0.1:18080`.
- **Round thử đã dừng ở pha `paused`, Round 1 tick 2/10.** Tick 1 đã chấm xong; tick 2 có flag được đặt nhưng chưa chấm SLA. Dữ liệu thử còn trong PostgreSQL và VM, gồm 2 lượt cướp flag thử. Không dùng trạng thái này để mở cuộc thi chính thức; cần lưu hồ sơ và tái tạo round/VM theo quy trình quản trị trước khi thi.

## Đã hoàn thành và kiểm chứng trực tiếp

| Hạng mục | Bằng chứng trên môi trường thật |
|---|---|
| Khởi động hạ tầng | ForcAD API và 3 port Website trả HTTP 200. Sửa bind nginx ForcAD vốn gắn IP host cũ `192.168.1.9`; giữ `127.0.0.1:18080`. |
| VM đội | 4/4 VM chạy Web, Crypto (3 service), Pwn/Rev và flag agent. Nginx proxy `10.90.0.11`–`.14`:80 → Web `127.0.0.1:8080`; `/health` trả 200. Nginx đã được bật tự khởi động trên 4 VM. |
| Checker Web/Pwn/Rev | 7 challenge × 4 đội = **28/28 CHECK `101 UP`** qua checker VM và SSH collector thật. |
| PUT/GET Web/Pwn/Rev | Tick 1 đặt **28/28 flag**; gọi GET lại **28/28 flag** đều `101 UP`. |
| Crypto | 3 challenge × 4 đội = **12/12 CHECK `101 UP`**. Trên team1, `curveball`, `padding_oracle`, `rsa_broadcast` đều PUT `101`, GET `101`, RESET `101` với flag thử. Chưa chạy Round 2 qua ticker ForcAD. |
| Nộp flag và tính điểm | team1 lấy flag team2: mỗi flag hợp lệ cộng 30 ATT/FlagPoints cho team1, trừ 30 DEF/FlagPoints của team2. Hai lượt hợp lệ tạo 2 capture trong `/api/client/arena/` và state của hai màn hình. Flag tick 1 nộp ở tick 2 bị từ chối (`Flag is invalid or too old`); nộp lặp bị từ chối (`Flag already stolen`). |
| SLA cuối tick | Tick 1 ghi 4 bản ghi SLA `101 UP`, mỗi đội `0.1`. Sau 2 capture, team1 có FlagPoints `2460`, Score `246`, SLA `0.1`; team2 `2340`, `234`, `0.1`; team3/team4 `2400`, `240`, `0.1`. Công thức Score = FlagPoints × SLA khớp dữ liệu thật. |
| Giao diện | Mở trực tiếp trong browser: scoreboard có 4 hàng đội, huy chương rank 1/2/3 nền trong suốt, các cột Flagpoint/Score/SLA/ATT/DEF và Round/Tick ở dưới; battlefield có 4 phi thuyền, boss và trạng thái `LIVE DATA CONNECTED`. |
| Kiểm thử local bổ sung | `python3 ops/challenge_testbed/run.py` qua **34 test**: checker mẫu, quản lý phiên bản/rollback 10 VM giả lập, Website import/archive/restore, PostgreSQL score/SLA/expiry. `displayServers.test.js` qua 1 test. Testbed này không thay thế kiểm thử rollout trên VM thật. |

## Lỗi phát hiện và đã sửa

1. ForcAD nginx không khởi động vì compose còn bind IP host cũ. Đã bỏ mapping IP cũ trong `platform/ForcAD-demo/docker-compose.yml` và khởi động lại các dependency.
2. Checker Web trả `104` do service chỉ nghe `127.0.0.1:8080`, trong khi checker gọi IP VM trên cổng 80. Đã cấu hình nginx proxy trên 4 VM; từ đó 28/28 health check UP.
3. Hai port hiển thị trả 200 nhưng CSS/JS không tải qua HTTP LAN: Helmet thêm `upgrade-insecure-requests`, khiến browser yêu cầu asset bằng HTTPS trên port HTTP. Đã chỉnh `platform/MekoDataCTF_Website/display-servers.js`, kiểm tra bằng browser và thêm assertion chống tái phát trong `tests/displayServers.test.js`.
4. Khi hai đội bằng điểm, phép gán rank trước đây có thể hiện “Rank 0” hoặc trùng hạng 2. Đã xếp hạng theo vị trí hàng (1, 2, 3, 4...) và dùng FlagPoints làm tiêu chí phụ khi Score bằng nhau. Ba huy chương được dựng thành SVG nền trong suốt, chỉ giữ vương miện, số, vòng lá và sao, vừa cột Rank; browser đã hiển thị đúng.

## Còn lỗi / chưa nghiệm thu

1. **Challenge động chưa được triển khai vận hành thật trên pool.** Lệnh `/usr/local/sbin/meko-challenge-agent` chưa được cài trên team1 (cần kiểm tra/cài cả roster). `ops/challenge_deploy/agent.py` hiện chỉ giải nén, ghi phiên bản và rollback; chính mã nguồn nói rõ không khởi chạy service challenge. Do đó local testbed “Finished” chỉ chứng minh quản lý gói/điểm mẫu, chưa chứng minh thêm/xóa challenge mới sẽ thay đổi service đang chạy, checker và VM đồng bộ. Cần hoàn thiện runtime, cài agent, stage checker và thử rollout/rollback trên VM thật khi round đã được lưu/tái tạo.
2. **Round 2 Crypto chưa được chấm qua ticker ForcAD.** CHECK và PUT/GET/RESET trực tiếp đều đạt, nhưng chưa kiểm chứng việc sinh flag, SLA, điểm và chuyển round liên tục trên pool thật.
3. **Chưa thử đủ tải 10 đội và 20 tick trên pool thật.** Hiện 4 đội active; test 10 target chỉ là giả lập local. Chưa đo độ trễ EventSource/hiệu ứng đạn bằng phép đo thời gian tự động; API capture và hai màn hình đã đồng bộ quan sát được.
4. **Score trong tick đầu bằng 0 cho tới lúc SLA tick 1 được chốt**, vì công thức dùng SLA tích lũy; FlagPoints/ATT/DEF vẫn cập nhật ngay khi nhận cờ. Đây là hệ quả của luật hiện tại nhưng gây cảm giác Score cập nhật chậm. Nếu muốn Score tức thời, cần chốt quy tắc hiển thị điểm tạm trong tick mà không thay đổi điểm chính thức.
5. **Collector RPC đang là hai tiến trình host chạy nền**, cấu hình SSH chặt đặt ở `/tmp/meko-pool154-strict-config`; chưa có systemd unit để tự bật sau khi host reboot. Sau reboot phải khởi động lại collector hoặc tạo service bền vững với đường dẫn cấu hình cố định.
6. Nginx trên VM team1 phát cảnh báo `sudo: unable to resolve host team1`; lệnh vẫn chạy và kiểm thử đạt. Nên bổ sung hostname vào `/etc/hosts` để log sạch.
7. Chưa chạy exploit tham chiếu end-to-end cho từng lỗ hổng và chưa xác nhận UX ở roster 5–10 đội trên browser thật. Kiểm thử lần này xác nhận service/checker/flag/score và màn hình với 4 đội.

## Lưu ý vận hành tiếp

- ForcAD đang `paused`, không tự chạy thêm tick. Có thể xem bảng điểm và chiến trường theo các URL ở trên; nếu tiếp tục round thử, dùng Admin chọn Round 1. Trước cuộc thi chính thức, lưu hồ sơ thử và tái tạo VM/round để tránh dùng lại flag và token thử.
- Endpoint nộp flag có giới hạn **2 request/giây trên mỗi token**; thử gửi quá nhanh nhận HTTP 429 theo cấu hình nginx. Client nộp flag cần xử lý 429 và retry có giãn cách.
- Không ghi token, mật khẩu, private key hoặc giá trị flag vào báo cáo này.
