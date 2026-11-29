# Khắc phục lỗi đặt cờ Round 2

Ngày 23/11/2026, tại Pool145, checker gọi `PUT` cho cả ba bài Crypto nhưng các lượt đặt cờ trả về `MUMBLE` (103). Đến tick 14, PostgreSQL ghi nhận 36 yêu cầu đặt cờ và 0 yêu cầu có `flag_id`. Phản hồi của agent xác nhận nguyên nhân bằng thông báo `Service rejected an earlier competition`.

## Nguyên nhân và thay đổi

ForcAD gửi `tick` nhưng thiếu `epoch`. Agent dùng mặc định `epoch=0`. Khi dịch vụ Crypto đã lưu mã phiên lớn hơn 0, nó từ chối ghi cờ từ phiên cũ.

- ForcAD lưu `competition_epoch` trong PostgreSQL dưới dạng thời gian Unix theo nanô giây và gửi cùng `seed` và `tick` cho checker Round 2. Pool145 đã từ chối mã phiên theo mili giây vì giá trị đó nhỏ hơn mã phiên dịch vụ đang giữ. Ticker tự nâng cấp mã phiên đã lưu theo mili giây khi nạp bản sửa.
- Ticker cấp mã phiên mới trước lượt `PUT` đầu tiên của lab Crypto, kể cả khi mở thẳng Round 2 hoặc dừng Round 1 rồi chuyển sang Round 2. Các tick sau và thao tác tạm dừng rồi tiếp tục dùng lại mã đó. Thay đổi này xử lý trường hợp mở phiên mới nhưng dịch vụ vẫn giữ tick cao hơn từ phiên trước.
- Khi thử lại một lượt đặt cờ chưa hoàn thành, ForcAD cập nhật `epoch` trên yêu cầu đã lưu và dùng lại giá trị cờ cũ. Các lượt đã có `flag_id` được bỏ qua.
- Dịch vụ Crypto so sánh phiên trước, rồi so sánh tick trong cùng phiên. Một lần `PUT` hợp lệ của phiên mới cập nhật phiên và tick trong cùng giao dịch SQLite. Battle log lưu lỗi phiên cũ hoặc tick cũ trong trường `reason`.

## Áp dụng trên Pool145

1. Chọn thời điểm ban tổ chức có thể tạm dừng vòng. Dừng vòng từ trang quản trị và chờ ticker xác nhận đã tạm dừng.
2. Với Docker Compose dùng bind mount như Pool145, nạp mã mới bằng `docker restart mekodatactf-pool145-admin-api-1 mekodatactf-pool145-ticker-1`. Ticker tự bổ sung cột PostgreSQL khi khởi động và chờ ban tổ chức chọn vòng.
3. Bộ agent và dịch vụ Crypto đang dùng trên Pool145 đã trả về lỗi phiên cũ và nhận trường `epoch`. Với môi trường mới hoặc máy còn dùng bộ mã cũ, dùng playbook [round2.yml](../labs/full_rounds/provisioning/round2.yml) để đưa agent và các dịch vụ Crypto lên cùng phiên bản trước khi chạy vòng.
4. Chọn lại Round 2 trong trang quản trị để tiếp tục phiên hiện tại. Theo dõi `checker_put` với trạng thái `101` và sự kiện `flag_placed`. Các tick đã chấm xong không được đặt lại cờ.

Câu truy vấn kiểm tra dưới đây chỉ hiển thị số lượt đặt cờ, gồm cả lượt đang chờ thử lại.

```sql
SELECT p.tick, COUNT(*) AS placements, COUNT(p.flag_id) AS placed
FROM MekodataPlacements AS p
JOIN Tasks AS t ON t.id = p.task_id
WHERE t.checker LIKE '/checkers/full_rounds_crypto/%'
GROUP BY p.tick
ORDER BY p.tick DESC;
```

Với ba đội và ba bài Crypto, một tick mà mọi checker đặt cờ thành công sẽ có `placements = 9` và `placed = 9`.

## Xác minh trên Pool145

Sau khi nạp ticker mới và tiếp tục Round 2 ngày 23/11/2026, cả chín lượt `PUT` của tick đầu Round 2 (tick nội bộ 11) trả về `101`. PostgreSQL ghi nhận đủ chín cờ cho ba đội và ba bài. Vòng tiếp tục từ tick đang tạm dừng.

Lần chạy kế tiếp phát hiện thêm lỗi `Service rejected an earlier tick` khi phiên mới dùng lại mã phiên trước. Kiểm thử của ticker bao phủ cả hai thứ tự mở vòng và kiểm tra rằng tick đầu Crypto lên lịch đủ chín lượt `PUT` và chín lượt `CHECK`, với đúng một lần cấp mã phiên kể cả khi dừng rồi tiếp tục.

## Pool146 · 24/11/2026: PUT thất bại sau khi chơi lại

**Hiện tượng:** Bản đồ flag ở Round 2 tick 1 hiển thị 0 flag. Ticker ghi `MUMBLE` (103) cho cả chín cặp đội–dịch vụ. PostgreSQL có 9 placement ở tick nội bộ 11 nhưng 0 `flag_id`.

**Nguyên nhân xác nhận:** Cả chín database Crypto trên VM còn `current_tick=14` từ lượt thi cũ. Lượt mới bắt đầu ở tick nội bộ 11, nên service trả `stale_tick`. Bản agent/service Pool146 chưa dùng `competition_epoch` mà ForcAD đã gửi; agent còn chuyển mọi lỗi PUT thành thông báo `Invalid crypto response`. Nút **Bắt đầu lại từ tick 0** chỉ xóa bảng điểm/flag trong PostgreSQL, không reset database của các service Crypto.

**Đã xử lý trong lượt đang chạy:** Dùng agent trên VM checker gọi `reset` cho ba bài ở cả ba IP đội. Cả chín lệnh trả 101; ForcAD retry và PostgreSQL ghi `9/9` flag ở tick 11, rồi `9/9` ở tick 12. Reset này chỉ xóa flag/tick trên service Crypto, không sửa database Web.

**Sửa lâu dài trong source và Pool146:**

1. `round2/crypto_ad/agent.py` chuyển `epoch` trong seed của ForcAD sang service và trả lý do rõ cho `stale_epoch`/`stale_tick`.
2. `round2/crypto_ad/service.py` lưu `competition_epoch` trong SQLite. Epoch mới cho phép tick thấp hơn và thay flag cũ trong cùng giao dịch; epoch cũ bị từ chối. Đã cài file lên cả ba VM đội, chưa restart service trong lúc tick đang tính điểm. Mã mới sẽ được nạp khi service restart lần tới.
3. `restart_competition()` gọi RPC reset chín service Crypto **sau khi lưu hồ sơ, trước khi xóa dữ liệu live và đưa về tick 0**. Nếu collector hoặc một service không xác nhận 101, thao tác trả lỗi và giữ hồ sơ đã lưu; quản trị viên có thể thử lại. Admin API Pool146 đã được tạo lại với mount RPC cần thiết; ticker không bị restart.
4. Bổ sung kiểm tra RPC reset và kiểm tra epoch bằng database tạm. Bài kiểm tra RPC chạy đạt trong container admin API; bài kiểm tra epoch chạy đạt trên team1 với runtime đã cài. Checker chức năng của cả ba dịch vụ team1 trả 101 sau khi phục hồi source.

**Lưu ý vận hành:** Hồ sơ đã lưu trong `MekodataArchives` được giữ để truy vết; “clear lịch sử” ở đây là xóa dữ liệu thi live và trạng thái flag/tick của VM. Chưa bấm nút restart thật để kiểm tra toàn bộ luồng khi cuộc thi còn đang chạy, vì thao tác đó sẽ kết thúc lượt hiện tại. Khi dùng nút ở lượt kế tiếp, kiểm tra 9 phản hồi reset và placement đầu tiên của Round 2 là `9/9`.

### Sự cố thiếu flag trong lượt tiếp theo cùng ngày

Ảnh dashboard lúc tick nội bộ 11 có `8/9` flag, thiếu ECDSA Nonce của team3. PostgreSQL xác nhận placement `(team3, ecdsa_nonce, 11)` không có `flag_id`; checker `check` vẫn trả 101. Probe trực tiếp với đúng seed và flag của placement cho thấy tiến trình service đang chạy trả `invalid_request` cho cả PUT và GET, dù record/flag trong SQLite khớp ForcAD và cùng database đọc được bằng tiến trình service mới. Nguyên nhân lỗi nội bộ chính xác của tiến trình cũ không có log traceback vì `Service.handle()` chuyển ngoại lệ thành `invalid_request`.

Đã restart ECDSA Nonce team3 để nạp mã service mới. Khi đó tick 12 đã bắt đầu, nên PUT của tick 11 bị từ chối `stale_tick` đúng thiết kế; không backfill flag cũ hoặc sửa điểm bằng tay. ForcAD đặt được flag ECDSA Nonce team3 ở tick 12. Các tiến trình cũ còn lại của team2 và team3 cũng liên tục trả MUMBLE ở tick 12, nên đã restart ba service team2 và hai service còn lại team3. Sau retry, PostgreSQL ghi **tick 12: 9 placement, 9 flag_id**; tick 11 giữ nguyên **8/9** để phản ánh đúng lượt thi. Team1 không cần restart.
