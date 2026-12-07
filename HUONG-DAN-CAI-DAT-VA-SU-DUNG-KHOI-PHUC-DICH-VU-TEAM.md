# Hướng dẫn vận hành và khôi phục dịch vụ đội — Full Rounds

Cập nhật: **07/12/2026**. Phạm vi: source MekoDataCTF, CyberRange **pool154**, lab `full_rounds`, 10 VM đội `team1`–`team10`.

> **Trạng thái triển khai:** source lưu/khôi phục phiên bản, mirror trên checker và giao diện quản trị đã được thêm vào repository. Chúng **chưa được cài trên VM pool154**: ngày 07/12 máy điều khiển không kết nối được bastion `10.32.8.175:22`. Vì vậy nút khôi phục chưa dùng được với đội thật cho tới khi chạy hai playbook ở mục 5 và kiểm tra đầu cuối. Trạng thái HTTP 200 của ForcAD/scoreboard không chứng minh dịch vụ VM đội đã hoạt động.

## 1. Phạm vi và kiến trúc hiện tại

ForcAD điều khiển round và chấm điểm. Collector nối ForcAD với VM checker; checker gọi dịch vụ của các VM đội. Mỗi VM đội có các dịch vụ Web, Crypto và Pwn/Rev riêng. Các dịch vụ của đội không chạy trong container ForcAD trên máy điều khiển.

| Nhóm | Dịch vụ trên mỗi VM đội | Cổng dịch vụ | Dữ liệu/cấu hình chính |
|---|---|---:|---|
| Web | `meko-boutique.service` và `apache2.service` | HTTP 80 (Apache proxy tới app cục bộ) | Source `/opt/meko-boutique`; dữ liệu `/var/lib/meko-boutique`; cấu hình `/etc/meko-boutique` |
| Crypto | `meko-crypto@curveball.service`, `meko-crypto@padding_oracle.service`, `meko-crypto@rsa_broadcast.service` | TCP 9011, 9012, 9013 | Source `/opt/meko-crypto`; dữ liệu `/var/lib/meko-crypto`; cấu hình `/etc/meko-crypto` |
| Pwn/Rev | `meko-challenges.service` quản lý Docker Compose | TCP 31337–31339 | Compose/source `/opt/meko-challenges`; cờ `/var/lib/meko-challenges`; cấu hình `/etc/meko-challenges` |
| Agent cờ Pwn/Rev | `meko-challenge-flag-agent.service` | TCP 9021 | `/etc/meko-challenges/agent.json`; dữ liệu cờ ở `/var/lib/meko-challenges` |

Crypto hiện có Curveball, Padding Oracle và RSA Broadcast. Unit ECDSA cũ đã được dừng và vô hiệu hóa trong playbook; đừng dùng `ecdsa_nonce` làm dịch vụ đang triển khai.

Các thành phần trên máy điều khiển:

| Thành phần | Lệnh/quản lý | Ghi chú |
|---|---|---|
| ForcAD | `python3 khoi-dong/meko.py server` / `stop-server` | Docker Compose ở `platform/ForcAD-demo`; lệnh dừng giữ dữ liệu database/volume |
| Bộ dịch vụ cờ và collector | `python3 khoi-dong/meko.py flag` / `collector stop` | `flag` bật các thành phần nền cần cho cờ và bật collector |
| Round | `python3 khoi-dong/meko.py round status|start|stop` | Dừng round trước khi dừng collector hoặc dịch vụ đội |
| Gateway SSH | `python3 khoi-dong/meko.py gateway start|stop|status` | Chỉ cần khi muốn mở cổng dịch vụ VM qua máy điều khiển |
| Website/scoreboard | Container website riêng hoặc tiến trình Node theo README của Website | Không được dừng tự động bởi `meko.py stop-server` |

Bộ khôi phục mới dùng `meko-code-history.service` trên từng VM đội để lưu source định kỳ khoảng 15 giây vào `/var/lib/meko-recovery`. Bridge trên máy điều khiển chuyển bản mới qua SSH tới kho mirror root-only trên VM checker. Chỉ admin đã đăng nhập mới gọi được API/giao diện khôi phục. Khi restore, agent lưu bản hiện tại, kiểm tra hash, dừng đúng unit, nạp lại source, khởi động và kiểm tra sẵn sàng; nếu lỗi, nó cố đưa bản ngay trước thao tác trở lại. Mỗi nhóm giữ tối đa 100 bản trên VM đội và mirror. Các thư mục dữ liệu/cờ/secret không nằm trong snapshot.

Thông tin lab/đội nằm trong [labs/full_rounds/lab.json](labs/full_rounds/lab.json), cấu hình SSH pool trong `ops/pool154/management-config`, inventory Ansible trong [labs/full_rounds/inventory-mekodatactf-10vm.yml](labs/full_rounds/inventory-mekodatactf-10vm.yml). Không chép khóa, token hoặc file `.env` vào tài liệu hay Git.

## 2. Dừng toàn bộ dịch vụ của cuộc thi

Thực hiện theo thứ tự để checker không tiếp tục gửi yêu cầu trong khi VM đội đang tắt. Các lệnh dưới đây chỉ dừng dịch vụ MekoDataCTF; giữ Docker Engine, SSH và mạng quản trị để còn kết nối bật lại.

### 2.1 Dừng round, collector và gateway

Chạy từ thư mục gốc repository:

```bash
python3 khoi-dong/meko.py round stop
python3 khoi-dong/meko.py collector stop
python3 khoi-dong/meko.py gateway stop
```

Round phải dừng trước collector. Gateway chỉ là tunnel quản trị/quan sát, không phải dịch vụ checker.

### 2.2 Dừng dịch vụ trên cả 10 VM đội

Lệnh này dừng Web, Crypto, agent cờ và các container Pwn/Rev. `meko-challenges.service` dùng `docker compose down` không kèm `-v`, nên dừng/xóa container và network của chall nhưng không xóa volume. Không dùng `docker compose down -v` hoặc lệnh xóa `/var/lib/meko-*` nếu cần giữ dữ liệu.

```bash
for n in $(seq 1 10); do
  team="team${n}"
  ssh -F ops/pool154/management-config "$team" \
    'sudo -n systemctl stop meko-challenges.service apache2.service meko-boutique.service meko-challenge-flag-agent.service meko-crypto@curveball.service meko-crypto@padding_oracle.service meko-crypto@rsa_broadcast.service' \
    || break
done
```

Nếu một host lỗi SSH hoặc `sudo` trả lỗi, dừng tại đó, xử lý kết nối/quyền rồi chạy lại cho host đó. Các unit đã dừng có thể nhận lệnh stop lần nữa.

### 2.3 Dừng Website và ForcAD trên máy điều khiển

Nếu dùng các container website hiện có:

```bash
docker stop meko-website-pool154 mekodatctf-website
```

Dừng ForcAD sau khi đã dừng round và collector:

```bash
python3 khoi-dong/meko.py stop-server
```

`stop-server` giữ dữ liệu ForcAD. Website không thuộc Compose ForcAD nên phải dừng riêng. Nếu tên container trên máy triển khai khác, xem `docker ps` và dừng đúng container MekoDataCTF; không dừng container của dự án khác.

### 2.4 Xác nhận đã dừng

Trên máy điều khiển:

```bash
docker ps --format '{{.Names}} {{.Status}}'
python3 khoi-dong/meko.py status
```

Trên từng VM đội, các unit phải ở trạng thái `inactive`; lệnh `ss` không được hiện các cổng dịch vụ:

```bash
sudo systemctl show -p ActiveState --value \
  meko-challenges.service apache2.service meko-boutique.service \
  meko-challenge-flag-agent.service meko-crypto@curveball.service \
  meko-crypto@padding_oracle.service meko-crypto@rsa_broadcast.service
sudo ss -ltnp | grep -E ':(80|9011|9012|9013|9021|31337|31338|31339)\b' || true
```

Lưu ý: kiểm tra riêng `meko-boutique.service` chưa đủ để kết luận Web đã tắt; Apache có unit độc lập. Tương tự, dừng systemd unit Pwn/Rev phải được xác nhận bằng việc các cổng 31337–31339 đã đóng.

## 3. Bật lại sau khi bảo trì

Khởi động dịch vụ đội trước, rồi bật collector và chỉ mở round sau khi kiểm tra xong.

### 3.1 Bật ForcAD

```bash
python3 khoi-dong/meko.py server
```

Lệnh này bật Compose ForcAD, chờ database rồi cập nhật schema. Nếu chỉ cần bật lại container đã dừng và không muốn gọi bước cập nhật schema, dùng:

```bash
docker compose -f platform/ForcAD-demo/docker-compose.yml start
```

### 3.2 Bật các dịch vụ đội

```bash
for n in $(seq 1 10); do
  team="team${n}"
  ssh -F ops/pool154/management-config "$team" \
    'sudo -n systemctl start apache2.service meko-boutique.service meko-crypto@curveball.service meko-crypto@padding_oracle.service meko-crypto@rsa_broadcast.service meko-challenge-flag-agent.service meko-challenges.service' \
    || break
done
```

`meko-challenges.service` khởi chạy Compose Pwn/Rev. Không khởi động `docker.service` bằng tay nếu systemd tự khởi động dependency; playbook cũng khai báo Docker là dependency của service này.

### 3.3 Bật Website, bộ cờ và collector

```bash
docker start meko-website-pool154 mekodatctf-website
python3 khoi-dong/meko.py flag
```

Nếu container Website chưa tồn tại, làm theo [README của Website](platform/MekoDataCTF_Website/README.md) để cài/chạy đúng môi trường của nó. Không tạo container mới bằng cách đoán biến môi trường hoặc copy secret từ container cũ.

### 3.4 Kiểm tra trước khi mở round

Từ gốc repository:

```bash
ansible-playbook -i labs/full_rounds/inventory-mekodatactf-10vm.yml \
  labs/full_rounds/provisioning/round-1-check-meko-boutique.yml
ansible-playbook -i labs/full_rounds/inventory-mekodatactf-10vm.yml \
  labs/full_rounds/provisioning/round-2-check-meko-crypto.yml
python3 khoi-dong/meko.py check
```

Playbook kiểm tra Round 1 xác nhận Web health và cổng Pwn/Rev trên các đội. Playbook Round 2 kiểm tra cổng Crypto 9011–9013. `meko.py check` chạy các checker với địa chỉ thử được cấu hình trong `khoi-dong/cau-hinh.conf`; xử lý lỗi trước khi mở round.

Khi các dịch vụ và collector đều sẵn sàng:

```bash
python3 khoi-dong/meko.py round start
```

Không mở round khi collector chưa chạy. Việc dừng/bật dịch vụ không xóa điểm hoặc SLA đã ghi; tick đã chấm vẫn giữ nguyên.

Sau khi cài bộ khôi phục theo mục 5, mở admin ForcAD để chọn **team → dịch vụ → Tải lịch sử**. **Lưu bản hiện tại** tạo một mốc thủ công. **Khôi phục** yêu cầu xác nhận và restart đúng dịch vụ; theo dõi ô **Thao tác gần nhất**, sau đó kiểm tra checker. Bridge lưu bản trên checker định kỳ; nếu bản cục bộ thiếu/hỏng, thao tác khôi phục sẽ thử lấy bản đã mirror.

## 4. Khôi phục dịch vụ khi code bị lỗi

### 4.1 Khởi động lại phiên bản hiện tại

Sau khi đã xác định nguyên nhân và sửa code, chỉ khởi động lại unit tương ứng trên đúng VM đội:

```bash
# Web
ssh -F ops/pool154/management-config team2 \
  'sudo -n systemctl restart meko-boutique.service apache2.service'

# Một dịch vụ Crypto
ssh -F ops/pool154/management-config team2 \
  'sudo -n systemctl restart meko-crypto@curveball.service'

# Pwn/Rev hoặc agent cập nhật flag
ssh -F ops/pool154/management-config team2 \
  'sudo -n systemctl restart meko-challenges.service meko-challenge-flag-agent.service'
```

Sau restart, kiểm tra trạng thái unit, log `journalctl -u <unit>`, cổng dịch vụ và health/checker. Trạng thái `active` chỉ xác nhận tiến trình đã chạy; kết quả kiểm tra chức năng mới xác nhận dịch vụ phục vụ đúng.

### 4.2 Triển khai lại source đã lưu trong repository

Nếu cần quay một dịch vụ về source baseline trong repository, trước tiên lưu lại bản code đội đang có để có thể đối chiếu. Sau khi chọn đúng commit/source đã duyệt, xem host đích trước bằng `--list-hosts`, rồi chạy đúng playbook cho một đội. Ví dụ từ gốc repository với team2:

```bash
ansible-playbook -i labs/full_rounds/inventory-mekodatactf-10vm.yml \
  labs/full_rounds/provisioning/install-meko-web.yml \
  --limit team2 --list-hosts

ansible-playbook -i labs/full_rounds/inventory-mekodatactf-10vm.yml \
  labs/full_rounds/provisioning/install-meko-web.yml \
  --limit team2
```

Thay playbook theo nhóm dịch vụ:

| Cần triển khai lại | Playbook |
|---|---|
| Web | `labs/full_rounds/provisioning/install-meko-web.yml` |
| Crypto | `labs/full_rounds/provisioning/round2.yml` |
| Pwn/Rev và flag agent | `labs/full_rounds/provisioning/install-meko-challenges.yml` |

Playbook cài đặt có thể ghi đè source và khởi động lại unit tương ứng. Đọc diff/commit, xác nhận `--limit` chỉ trúng đúng đội và giữ lại dữ liệu cần thiết trước khi chạy. Không chạy `provisioning/playbook.yml` cho toàn bộ 10 đội để xử lý sự cố của một đội.

### 4.3 Giới hạn khôi phục hiện tại

- Cho tới khi cài playbook mới trên pool154, chỉ có thể restart hoặc triển khai lại baseline như mục 4.1–4.2. Snapshot mới không thể tạo ngược về thời gian trước lúc agent được bật.
- Sau khi cài, chỉ các file source được bộ ghi theo dõi mới có thể khôi phục. Thư mục ẩn, `data`, `flags`, `node_modules`, venv, secret, token và file cờ bị loại trừ. Mỗi bản giới hạn 3.000 file và 64 MiB; file đơn lẻ tối đa 20 MiB.
- Dữ liệu Web, dữ liệu/cờ Crypto, token, file cờ và database không phải source code. Playbook phục hồi source không được dùng như quy trình rollback dữ liệu.
- Restart hoặc khôi phục source không hoàn tác tick, điểm, SLA, flag capture, token hay round state đã lưu trong ForcAD.
- Có thể phát sinh downtime và bị checker ghi nhận trong tick đang diễn ra. Chọn thời điểm bảo trì phù hợp; không có cơ chế miễn SLA tự động.

## 5. Cài bộ khôi phục và nghiệm thu trên pool154

Hai playbook mới đã có trong source. Khi đường SSH vào pool154 hoạt động, chạy từ gốc repository:

```bash
ansible-playbook -i labs/full_rounds/inventory-mekodatactf-10vm.yml \
  labs/full_rounds/provisioning/install-meko-recovery.yml --list-hosts
ansible-playbook -i labs/full_rounds/inventory-mekodatactf-10vm.yml \
  labs/full_rounds/provisioning/install-meko-recovery.yml
ansible-playbook -i labs/full_rounds/inventory-mekodatactf-10vm.yml \
  labs/full_rounds/provisioning/install-meko-recovery-checker.yml
```

Playbook đội cài `agent.py`, kho root-only và `meko-code-history.service` trên cả 10 VM. Playbook checker cài bộ nhận/kiểm tra archive và kho mirror. `provisioning/playbook.yml` cũng đã nhập hai playbook này cho lần cài mới toàn bộ lab. Trước khi áp dụng cho pool thật, bảo đảm `--list-hosts` có đủ `team1`–`team10` và `checker`.

Nghiệm thu trong một round thử:

1. Xác nhận unit `meko-code-history.service` đang `active` và kho có ít nhất một bản cho Web, ba Crypto, Pwn/Rev trên từng đội.
2. Mở admin ForcAD, tải lịch sử đúng đội/dịch vụ; tạo một mốc thủ công. Kiểm tra bản đó xuất hiện ở mirror trên checker sau lượt đồng bộ.
3. Trên một VM thử, tạo thay đổi source có kiểm soát; chọn bản trước đó trên admin, restore và xác nhận source/port/health/checker đúng. Kiểm tra log `/var/lib/meko-recovery/restore-audit.jsonl`.
4. Thử trường hợp bản archive cục bộ hỏng để xác nhận lấy được bản mirror; thử dịch vụ không khởi động được để xác nhận hoàn nguyên source trước restore.
5. Kiểm tra admin chưa đăng nhập không truy cập được API; POST sai Origin bị chặn. Xác nhận tick và SLA đã ghi không bị sửa bởi thao tác restore.

Chưa chạy các bước nghiệm thu VM thật ở trên vì bastion pool154 đang timeout. Không mở round thi để thử chức năng khôi phục.

## 6. Checklist sự cố

1. Ghi lại team, service, round/tick, thời điểm, triệu chứng và log liên quan.
2. Xác nhận round/collector đang ở trạng thái nào; nếu bảo trì toàn hệ thống, dừng round trước.
3. Kiểm tra unit và log trên đúng VM bằng `systemctl status` và `journalctl -u <unit>`.
4. Kiểm tra cổng/health từ checker hoặc gateway; lỗi SSH/mạng không đủ để kết luận source hỏng.
5. Nếu chỉ cần restart, khởi động lại đúng unit. Nếu cần source baseline, lưu bản hiện tại, xác nhận commit và deploy với `--limit teamN`.
6. Chạy checker/health tương ứng và theo dõi tick kế tiếp. Không sửa điểm/SLA thủ công để che downtime.
7. Ghi lại hành động và kết quả cho BTC; hiện hệ thống chưa tự tạo audit trail khôi phục.

## 7. Quản lý đội trong ForcAD

Đăng nhập trang quản trị ForcAD tại `http://192.168.1.9:18080/admin/`. Ở bảng điểm trong admin, dùng **Thêm đội** để tạo đội; mỗi đội chiếm một slot cố định trong pool: `team1`–`team10` tương ứng `10.90.0.11`–`10.90.0.20`. Hiện có 4 đội đang hoạt động; slot tiếp theo của pool là `team5` / `10.90.0.15`. Không tạo đội thứ 11: giao diện khóa nút khi đủ 10 và backend từ chối bằng HTTP 409.

Để bỏ một đội khỏi round, mở đội trong admin và chọn **Ngừng đội**. Đây là ngừng mềm: điểm/lịch sử được giữ, đội bị loại khỏi bảng điểm đang thi và token nộp flag cũ bị thu hồi. Muốn đưa lại cùng slot, sửa đội đã ngừng và bật **Đang thi**; không tạo bản ghi trùng.

Các thao tác này hiện chỉ cập nhật roster/token trong ForcAD. Chúng chưa tự bật hoặc tắt dịch vụ trên VM pool154, cũng không tạo/xóa VM. Sau khi thêm hoặc kích hoạt đội, chỉ mở round khi dịch vụ của slot đó đã được bật và checker xác nhận khỏe; việc đồng bộ tự động tới VM cần hoàn tất sau khi SSH/VPN pool154 truy cập được.

## 8. Trạng thái đã xác nhận

Ngày 04/12/2026, hệ thống đã được dừng theo yêu cầu:

- Round `full_rounds`: `phase=ready`, `tick=0`, `running=false` trước khi dừng; không có round đang chạy.
- Collector trong ForcAD bridge đã dừng; tunnel SSH gateway thực tế đã đóng.
- Website và các Compose stack ForcAD đang chạy trên máy điều khiển đã dừng; database/volume không bị xóa.
- Trên `team1`–`team10`, các unit Web, Crypto, Pwn/Rev và flag agent đã dừng; các cổng 80, 9011–9013, 9021 và 31337–31339 đã được xác nhận đóng.
- Docker Engine, SSH và dịch vụ hệ điều hành phục vụ quản trị VM vẫn chạy để có thể bật hệ thống lại.

Ngày 07/12/2026, ForcAD và website trên máy điều khiển đã được bật lại. `http://192.168.1.9:18080/` và `http://192.168.1.9:3000/scoreboard` trả HTTP 200; scoreboard có 4 đội, round `ready`, tick 0, `running=false`. IP LAN đổi nên bind nginx và `khoi-dong/cau-hinh.conf` đã cập nhật. Bastion `10.32.8.175:22` timeout, nên trạng thái hiện tại của VM đội **chưa xác nhận lại được** và bộ khôi phục mới **chưa triển khai lên VM**. Không suy ra trạng thái VM từ kết quả kiểm tra ngày 04/12.

Lần kiểm tra ngày 07/12, các container ForcAD (PostgreSQL, Redis, RabbitMQ, bridge, API và nginx), website scoreboard và ClamAV đã chạy. `/scoreboard/state` trả HTTP 200 với đúng 4 đội. Trang quản trị ForcAD có thao tác thêm/ngừng đội; backend từ chối đội đang thi thứ 11 bằng HTTP 409, ngừng đội giữ lịch sử và thu hồi token nộp flag. Roster hiện tại không bị thay đổi trong lúc kiểm thử. Round vẫn đóng; collector và checker chưa chạy trên VM đội. Vì chưa có VPN, trạng thái checker `-1` không phải kết quả health check mới và không xác nhận dịch vụ đội đang UP. Thao tác thêm/ngừng ở ForcAD hiện chỉ đồng bộ roster và token trong ForcAD; chưa cấp hoặc tắt VM/service CyberRange tự động.

### Kết quả kiểm thử cục bộ ngày 07/12

| Phạm vi | Kết quả |
|---|---|
| Website | 35/35 bài Node.js pass; gồm checker-batch/UI, capture và SLA effects, admin phân đội, CSRF, rate limit, upload/report |
| ForcAD backend | 24/24 bài unittest pass; gồm cộng SLA, profile round, RPC, đặt cờ crypto, audit capture, giới hạn 10 đội, ngừng đội và thu hồi token |
| Crypto | 2/2 luồng Curveball và RSA Broadcast pass; Padding Oracle được khai thác end-to-end qua CBC rồi giải lớp KDF/XOR, khôi phục đúng flag thử |
| Pwn/Rev | 5/5 bài checker/flag-agent pass với binary Rev thật và service stub cho Pwn |
| Blockchain | 2/2 bài Foundry pass; thử thêm trên Anvil JSON-RPC: attacker nạp 1 ETH, rút được 11 ETH, vault còn 0 |
| Flag store | 1/1 bài kiểm tra retry, cách ly và hết hạn pass |
| ClamAV | File sạch được nhận; mẫu kiểm thử EICAR bị chặn; scanner khỏe ở `127.0.0.1:3310` |
| Quyền khôi phục | API lấy lịch sử khi chưa đăng nhập trả HTTP 403 |
| HTTP/load smoke | Admin, scoreboard và state đều HTTP 200; 8 request state đồng thời đều 200, p50 4,2 ms, p95/max 11,6 ms trên LAN. Đây chỉ là smoke test nhỏ, không phải kiểm thử công suất |

Các test trên chạy cục bộ/isolated, không ghi điểm vào round thật. Đã kiểm tra HTTP 200 cho admin, scoreboard và state; API quản trị trả 403 khi chưa đăng nhập; scoreboard công khai không có nút thêm/ngừng đội. Chưa kiểm thử tấn công hoặc luồng check/put/get trên 10 VM, chưa xác nhận ForcAD chấm điểm từ checker trực tiếp, mirror/restore từ VM checker, đồng bộ thao tác roster sang VM/service, hoặc Blockchain RPC/observer. Những bước đó cần VPN và triển khai đúng inventory pool154.

## 9. Tài liệu liên quan

- [README Full Rounds 10VM](labs/full_rounds/README.md) — inventory, dịch vụ và playbook triển khai.
- [Playbook cài Web](labs/full_rounds/provisioning/install-meko-web.yml).
- [Playbook cài Crypto](labs/full_rounds/provisioning/round2.yml).
- [Playbook cài Pwn/Rev](labs/full_rounds/provisioning/install-meko-challenges.yml).
- [CLI khởi động và dừng hệ thống](khoi-dong/README.md).
- [Luồng hệ thống](docs/SO-DO-LUONG-HE-THONG.md).
