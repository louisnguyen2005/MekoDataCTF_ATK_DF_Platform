# Báo cáo kiểm thử thực tế CyberRange pool 154 — 08/12/2026

## Kết luận và trạng thái bàn giao

Hệ thống đã chạy thật với CyberRange pool `154`, sandbox `4129a009-7308-4f23-ad0c-419fad67ca40`. ForcAD, Website, scoreboard và battlefield đang phục vụ tại các địa chỉ sau:

| Thành phần | Địa chỉ | Kết quả |
|---|---|---|
| Website và trang quản trị | http://10.10.41.150:3000/ | HTTP 200; `/admin/teams` chuyển đến đăng nhập khi chưa có phiên |
| Scoreboard riêng | http://10.10.41.150:3001/ | HTTP 200; dữ liệu trực tiếp và 7 cột đúng yêu cầu |
| Battlefield riêng | http://10.10.41.150:3002/ | HTTP 200; 3D và dữ liệu trực tiếp |
| ForcAD | `http://127.0.0.1:18080/` trên host | API nội bộ, không mở công khai |

**Sau kiểm thử, cuộc thi đã được đưa về `ready`, Round 1, tick 0, `running=false`, đúng 4 đội active (`team1`–`team4`), không còn flag Round 1 của lượt thử.** Các lượt thử được lưu trong ForcAD archives `f038f68e-c000-41c0-9fdc-14a1337e6de3`, `7bfe8cc4-2019-468a-919b-26c900b7ec7c`, và lượt tấn công mới nhất `9c463393-9916-47ac-8832-e1362b1ce64b`. Pool vẫn có sẵn 10 VM (`10.90.0.11`–`10.90.0.20`), trong đó team5–team10 đang inactive trong roster.

## Challenge thực sự đang cài và có checker trên VM

| Round | Service | Challenge | Số VM kiểm tra |
|---|---|---|---:|
| 1 | Web | `csrf`, `path_traversal`, `jwt`, `backup` | 10 |
| 1 | Pwn | `veighty_machinery`, `treasury` | 10 |
| 1 | Rev | `string_cheese` | 10 |
| 2 | Crypto | `curveball`, `padding_oracle`, `rsa_broadcast` | 10 |

Tổng cộng **10 challenge vận hành trên mỗi VM** theo checker hiện hành: 7 cho Round 1 và 3 cho Round 2. Trên cả 10 VM, các unit `meko-boutique`, ba unit `meko-crypto@...`, `meko-challenge-flag-agent`, `meko-challenges` và `nginx` đều `active`. Nginx Web proxy nghe IP VM cổng 80 và chuyển đến service cổng 8080. Các VM inactive vẫn chạy service để sẵn sàng khi admin kích hoạt đội.

Các task `sqli`, `idor`, `ecdsa_nonce`, `upload` và task thử cũ còn xuất hiện dưới dạng bản ghi **inactive** trong ForcAD; chúng không thuộc 10 challenge đang chấm. Chưa có blockchain service/chain chạy trên pool.

### Catalog chưa được triển khai lên VM

Website có **45 challenge draft**, 45 version, và **0 bản ghi kết quả rollout VM**. Web/Crypto gồm 20 prototype có checker mẫu; Pwn/Rev/Blockchain gồm 25 build candidate chưa có checker. Trên cả 10 VM không có `/usr/local/sbin/meko-challenge-agent`. Agent hiện trong source chỉ lưu gói và đổi con trỏ version, chưa khởi chạy challenge. Vì vậy **45 bài này là kho để chuẩn bị, không phải 45 bài đang phục vụ trên pool**.

| Service | Số bài catalog | Trạng thái |
|---|---:|---|
| Web | 10 | draft / prototype |
| Crypto | 10 | draft / prototype |
| Pwn | 10 | draft / build candidate, thiếu checker |
| Rev | 10 | draft / build candidate, thiếu checker |
| Blockchain | 5 | draft / build candidate, thiếu checker và blockchain runtime |

Danh sách đầy đủ:

- Web: `web.debug.config`, `web.exception.failopen`, `web.header.trust`, `web.import.unsigned`, `web.mass-assignment.profile`, `web.race.coupon`, `web.reset.predictable`, `web.ssrf.preview`, `web.ssti.vault`, `web.xxe.invoice`.
- Crypto: `crypto.cbc.bitflip`, `crypto.dh.small-exponent`, `crypto.ecb.suffix-oracle`, `crypto.hash.truncated-mac`, `crypto.lcg.predict`, `crypto.rsa.broadcast`, `crypto.rsa.close-primes`, `crypto.rsa.common-modulus`, `crypto.rsa.shared-prime`, `crypto.rsa.wiener`.
- Pwn: `pwn.fmt.write-gate`, `pwn.heap-note-overflow`, `pwn.integer-wrap.cargo`, `pwn.off-by-one-packet`, `pwn.oob.control-room`, `pwn.relative-read-vault`, `pwn.ret2win.buoy`, `pwn.signed-debit`, `pwn.uaf.archivist`, `pwn.union-badge`.
- Rev: `rev.arithmetic.nebula`, `rev.base64.trace`, `rev.bytecode.nova`, `rev.hash.astra`, `rev.lookup-table.mango`, `rev.permutation.orbit`, `rev.rolling-state.compass`, `rev.rotate.falcon`, `rev.string-reversal.vector`, `rev.vm.comet`.
- Blockchain: `blockchain.bridge-replay`, `blockchain.delegate-vault`, `blockchain.oracle.spot-price`, `blockchain.reentrancy.escrow`, `blockchain.uninitialized.registry`.

## Kiểm thử chức năng thực tế

| Hạng mục | Phương pháp và kết quả |
|---|---|
| Luồng mạng | Host kết nối SSH qua bastion `10.32.8.175` tới cả 10 VM; HTTP Website và hai port hiển thị trả 200. Hai collector RPC host đang chạy. |
| Roster / phi thuyền | Gọi ForcAD Admin API thêm liên tiếp team5–team10: active count 4→10, battlefield dựng đủ 10 tàu, scoreboard có 10 hàng và rank 1–10. Gỡ từng đội team10→team5: active count về 4, battlefield còn đúng 4 tàu. Nhãn Fleet đã được bỏ khỏi HUD theo yêu cầu giao diện. |
| Website Admin Add/Remove | Đăng nhập quản trị qua form Website có CSRF, mở `/admin/teams`, bấm luồng POST gỡ team3: 4→3; sau đó thêm lại team3: 3→4. ForcAD roster cuối cùng xác nhận 4 đội. |
| Web/Pwn/Rev Round 1 | 7 bài × 4 đội active: **28/28 CHECK UP**, ticker PUT 28/28 flag tick đầu, GET 28/28 UP. |
| Crypto Round 2 | Bật slot 2 qua ForcAD thật, qua preview tới tick 11. Ticker PUT **12/12 flag** cho 3 bài × 4 VM; GET lại **12/12 UP**. Kết tick 11 có **4/4 SLA status 101**. Sau đó dừng, lưu archive và reset. |
| Cướp flag và điểm | Round 1: 2 lần nộp flag hợp lệ; flag quá hạn và nộp trùng đều bị từ chối. Round 2: 1 lần nộp flag hợp lệ team1→team2. ATT/FlagPoints tăng 30 cho đội tấn công, DEF/FlagPoints giảm 30 cho đội bị tấn công ngay khi nhận. Sau chốt SLA tick 11, điểm Round 2 hiển thị team1 243, team2 237, hai đội còn lại 240. |
| Tấn công đội 1→2/3/4 (lượt mới nhất) | Đã xác nhận token Website của team1 trùng ForcAD. Sau khi ticker đặt đủ 28 flag tick 1, team1 gửi 7 flag cho mỗi đối thủ; **21/21 được nhận**. Team1: FlagPoints 2400→3030, ATT 0→630. Mỗi đối thủ: FlagPoints 2400→2190, DEF 0→−210. Capture log có đủ 7 capture cho từng victim. Gửi lại flag bị từ chối trong 27,9 ms. Các request quá dày nhận HTTP 429; chờ theo giới hạn rồi gửi lại thì thành công. Lượt này dừng trước chốt SLA nên Score còn 0 theo công thức hiện hành; SLA/Score tick đã được kiểm chứng riêng trong Round 2 ở trên. |
| Xếp hạng / hiển thị | 4 và 10 hàng hiển thị đúng; rank là vị trí 1, 2, 3… không trùng. Ba huy chương có nền trong suốt. Đã tăng độ đục bảng để ảnh nền không lộ chữ mẫu xuyên qua hàng và sắp thứ tự tên đội có số theo thứ tự tự nhiên khi bằng điểm. |
| Sức tải CHECK | Quét 100 cặp challenge/VM cùng lúc với 10 worker: 99/100 UP, một lỗi `Sandbox agent unavailable` tạm thời ở team1 Crypto; kiểm tra lại riêng 3 lần đều UP. Quét 100 cặp với 8 worker: **100/100 UP trong 31,36 giây**. Đây là phép thử kiểm tra dịch vụ, chưa phải đo tải nộp flag từ người chơi. |
| Bộ test local/testbed | `python3 ops/challenge_testbed/run.py`: **34/34 test đạt**, gồm challenge package/checker 8, triển khai/rollback mô phỏng 10 VM 12, Website import/archive/restore 7, ForcAD/PostgreSQL flag-expiry/SLA/score 7. Bộ này cô lập, không thay cho VM thật. Checker Rev riêng: **6/6 test đạt**. |

## Lỗi đã sửa trong lượt này

1. team5–team10 có service đã cài nhưng chưa bật/nginx chưa cấu hình hoạt động. Đã bật và `enable` các unit Web, Crypto, Pwn/Rev, flag agent và nginx trên 6 VM; kiểm tra dịch vụ trên cả 10 VM.
2. `string_cheese` trả CHECK `103` ngay sau reset vì flag file rỗng. Đã sửa checker để xác nhận đủ bốn lớp Rev khi vault chưa có flag, nhưng vẫn yêu cầu `Vault opened` với PUT/GET sau khi cắm flag. Test mới `test_rev_check_after_competition_reset` đạt; triển khai checker lên VM checker; 10/10 Rev CHECK trở lại `101 UP`.
3. Scoreboard để lộ chữ của ảnh nền mẫu qua bảng. Đã chỉnh độ đục bảng, kiểm tra bằng ảnh thật; thêm so sánh số tự nhiên cho tên `team5`…`team10` khi bằng điểm.
4. team10 có flag Rev rỗng trước đợt reset đầu tiên và trả CHECK 103; đã sửa tạm file kiểm tra trên VM. Sau khi reset, bản sửa checker ở mục 2 xử lý đúng trạng thái chưa có flag cho toàn bộ VM.

## Ảnh chụp kiểm thử

- [Scoreboard Round 2 với 4 đội](screenshots/pool154-2026-12-08/scoreboard-round2-4teams.png)
- [Battlefield 4 phi thuyền, Round/Tick ở đáy và không có nhãn Fleet](screenshots/pool154-2026-12-08/battlefield-4teams.png)
- [Battlefield trên màn hình 760×600](screenshots/pool154-2026-12-08/battlefield-bottom-hud-small.png)
- [Scoreboard với 10 đội](screenshots/pool154-2026-12-08/scoreboard-10teams.png)
- [Battlefield 10 phi thuyền, Round/Tick ở đáy và không có nhãn Fleet](screenshots/pool154-2026-12-08/battlefield-10teams.png)

Ảnh scoreboard và battlefield chụp ở 1280×720 từ trình duyệt thật. Ảnh scoreboard 10 đội chụp ở trạng thái `ready` sau reset: FlagPoints mặc định 2.400, Score và SLA bằng 0 vì chưa chấm tick mới. Đây là dữ liệu kiểm thử roster, không phải điểm cuộc thi chính thức. HUD battlefield hiện không còn nhãn “FLEET”; Round/Tick chạy ngang ở đáy, nút loa nằm sát góc trên bên phải.

## Chưa đạt / cần hoàn thiện trước nghiệm thu toàn bộ

1. **Triển khai challenge động chưa hoàn chỉnh.** Cần xây runtime chạy gói trên VM, cài agent, liên kết checker và ForcAD task theo phiên bản, kiểm thử apply/remove/rollback trên 10 VM thật. 25 bài Pwn/Rev/Blockchain còn thiếu checker; blockchain thiếu node/chain và pipeline đặt/lấy flag. Không được đánh dấu 45 bài catalog là đã chạy.
2. **Luồng đăng ký đội mới từ đầu tới cuối chưa nghiệm thu.** Website Admin Add/Remove đã chạy thật với team3 đã đăng ký, nhưng database Website mới có đội ghép với team1–team3; team4 active trong ForcAD chưa có đội Website tương ứng, còn team5–team10 chưa đăng ký nên không xuất hiện trong danh sách Add của admin. Cần thử một đội mới tự đăng ký, ghép slot, admin kích hoạt và xác nhận phi thuyền mới. Không nên tự tạo account giả cho các đội chưa đăng ký.
3. **Chưa chạy exploit tham chiếu end-to-end cho từng challenge**, chưa đo tải nộp flag đồng thời từ người chơi, chưa đo độ trễ đạn/âm thanh theo khung hình. Các phép CHECK/PUT/GET và nộp cờ ở trên xác nhận vận hành cơ bản, không chứng minh độ khó hay đường khai thác của từng bài.
4. Collector host vẫn là hai tiến trình nền và SSH config ở `/tmp`; sau reboot cần chạy lại. Nên chuyển thành systemd unit với SSH config cố định. Một lượt CHECK Crypto lỗi tạm thời khi 10 worker song song cần theo dõi và điều chỉnh concurrency/timeout trước tải tối đa.
5. Trong tick đầu, Score chính thức bằng 0 cho tới lúc chốt SLA, dù FlagPoints và ATT/DEF đổi ngay. Đây là hành vi theo luật `Score = FlagPoints × SLA`; nếu muốn người xem thấy điểm tạm tức thì cần quy định riêng giá trị hiển thị tạm, không thay công thức điểm chính thức.

Các hạng mục catalog/runtime, checker còn thiếu, blockchain runtime, đội mới chưa đăng ký và dịch vụ collector sau reboot vẫn là phần chưa nghiệm thu; đợt này không đánh dấu chúng là hoàn tất. Testbed mô phỏng đã qua 34 test nhưng chưa chạy gói catalog mới lên các VM thật.

Không lưu token, mật khẩu, private key hoặc giá trị flag trong báo cáo và ảnh.
