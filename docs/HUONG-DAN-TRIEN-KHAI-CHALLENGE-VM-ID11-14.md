# Triển khai gói challenge lên VM đội — ID 11–14

Tài liệu này áp dụng cho **pool 154** và bộ gói trong kho challenge của website. Các lệnh `plan`/`preflight` chỉ đọc; lệnh thay đổi VM phải có `--execute`. Hiện đã kiểm thử trên VM giả lập local, **chưa chạy trên VM CyberRange**. Chỉ chọn các đội đang hoạt động trong roster ForcAD; không mặc định triển khai lên cả mười slot.

## Phạm vi đã làm

| ID | Chức năng | Kết quả local |
|---|---|---|
| 11 | Đọc alias `team1`–`team10`, kiểm tra khóa riêng và host key ghim, tạo OpenSSH config riêng với `StrictHostKeyChecking yes` và `ProxyJump` | Preflight pool 154 kiểm đủ 10 VM; `ssh -G` xác nhận tùy chọn nghiêm ngặt |
| 12 | Chuyển gói qua stdin SSH, kiểm SHA-256 và danh tính manifest trên VM, giải nén vào release riêng, đổi phiên bản hiện hành lặp lại an toàn | Gói thật `web.ssti.vault@0.1.0` đã apply hai VM giả lập; apply lần hai trả `unchanged` |
| 13 | Lưu `current` và `previous` trong một tệp state thay thế nguyên tử; khi đợt lỗi, hoàn tác các VM đã đổi, ghi rõ `failed`/`rolled_back`/`rollback_failed` | Kiểm thử lỗi mạng, mất phản hồi sau apply và lỗi rollback |
| 14 | `remove` chỉ bỏ trạng thái hiện hành của đúng challenge, giữ bản release; `restore` nhận đúng phiên bản và digest từ kho, `rollback` về bản trước | Đã thử remove → rollback → restore trên hai VM giả lập |

`ops/challenge_deploy/agent.py` **chỉ quản lý gói** trong `/var/lib/meko-challenge-library`. Nó không chạy mã thử thách, không sửa `/opt/meko-challenges`, không ghi/xóa flag và không đăng ký checker. Việc gắn service vào runtime, health check put/get và ForcAD nằm ở ID 15–17 và bước tích hợp tiếp theo. Đừng coi `apply` là challenge đã mở cho thí sinh.

## 1. Kiểm thử local trước khi nối CyberRange

Từ thư mục gốc project:

```sh
python3 -m unittest discover -s ops/challenge_deploy -p 'test_*.py' -v
```

Tạo bản sao DB riêng vì SQLite đang dùng WAL; không sao chép riêng tệp `.db` bằng `cp` khi website còn chạy:

```sh
mkdir -p /tmp/meko-challenge-demo
python3 - <<'PY'
import sqlite3
with sqlite3.connect('platform/MekoDataCTF_Website/data/mekodata.db') as source:
    with sqlite3.connect('/tmp/meko-challenge-demo/site.db') as target:
        source.backup(target)
PY
```

Chạy một gói thực trên VM giả lập local. Thay ID/phiên bản bằng gói đã có trong kho nếu cần:

```sh
python3 ops/challenge_deploy/cli.py apply web.ssti.vault --version 0.1.0 \
  --targets team1,team2 --db /tmp/meko-challenge-demo/site.db \
  --local-vms /tmp/meko-challenge-demo/vms
# Lệnh trên chỉ in kế hoạch. Lệnh sau mới thay đổi VM giả lập:
python3 ops/challenge_deploy/cli.py apply web.ssti.vault --version 0.1.0 \
  --targets team1,team2 --db /tmp/meko-challenge-demo/site.db \
  --local-vms /tmp/meko-challenge-demo/vms --execute
python3 ops/challenge_deploy/cli.py status web.ssti.vault --targets team1,team2 \
  --db /tmp/meko-challenge-demo/site.db --local-vms /tmp/meko-challenge-demo/vms
```

Mỗi thao tác có sự kiện `vm_*` và dòng `catalog_vm_results` riêng cho từng VM. Trang admin `/admin/challenges/:id` đọc cùng DB và hiển thị kết quả. Exit code `0` nghĩa tất cả đích thành công; `2` nghĩa đợt chỉ thành công một phần hoặc hoàn tác lỗi; `1` là lỗi trước/ngoài đợt.

## 2. Chuẩn bị SSH thật

1. Kết nối VPN và xác nhận pool đúng là **154**. Kiểm tra danh sách đội đang active tại admin/ForcAD rồi chọn chính xác `--targets`.
2. Đối chiếu fingerprint host key của bastion, `man` và từng VM với nguồn CyberRange tin cậy trước khi dùng `ops/pool154/known-hosts`. Không chấp nhận key mới tự động.
3. Khóa riêng ở `~/.ssh/pool-id-154-management-key` phải thuộc operator/root và mode `0600`. Không đưa khóa vào repo, gói challenge hay log.
4. Trên **mỗi VM đội**, cài agent bằng quyền root và cấp đúng một lệnh sudo cho user SSH `debian`:

```sh
sudo install -o root -g root -m 0755 /tmp/meko-challenge-agent.py /usr/local/sbin/meko-challenge-agent
sudo install -d -o root -g root -m 0700 /var/lib/meko-challenge-library
printf '%s\n' 'debian ALL=(root) NOPASSWD: /usr/local/sbin/meko-challenge-agent *' \
  | sudo tee /etc/sudoers.d/meko-challenge-agent >/dev/null
sudo chmod 0440 /etc/sudoers.d/meko-challenge-agent
sudo visudo -cf /etc/sudoers.d/meko-challenge-agent
```

Các lệnh trên chạy **trên từng VM**. Sao chép `ops/challenge_deploy/agent.py` tới `/tmp/meko-challenge-agent.py` của VM bằng kênh quản trị đã kiểm chứng trước khi chạy `install`, rồi xóa bản tạm. Agent dùng Python 3 chuẩn, không cần cài package Python ngoài. Tài khoản SSH không cần quyền ghi vào thư mục release; chỉ sudo được agent cố định. Nên tạo tài khoản triển khai riêng thay cho `debian` khi có thể và cập nhật `User` của alias tương ứng.

Preflight trên máy điều khiển, **không mở SSH**:

```sh
python3 ops/challenge_deploy/cli.py preflight web.ssti.vault \
  --targets team1,team2,team3,team4 --transport ssh \
  --key ~/.ssh/pool-id-154-management-key
```

Preflight từ chối host key thiếu, key quyền quá rộng, alias sai và cấu hình jump không hợp lệ. CLI tạo config SSH tạm với `StrictHostKeyChecking yes`, `BatchMode yes`, `ForwardAgent no`; nó bỏ tùy chọn `StrictHostKeyChecking False` trong `management-config` gốc.

## 3. Triển khai thật sau khi kết nối VPN

Trước tiên xem kế hoạch và trạng thái từng VM:

```sh
python3 ops/challenge_deploy/cli.py plan web.ssti.vault --version 0.1.0 \
  --targets team1,team2,team3,team4
python3 ops/challenge_deploy/cli.py status web.ssti.vault \
  --targets team1,team2,team3,team4 --transport ssh \
  --key ~/.ssh/pool-id-154-management-key
```

Khi host key, agent và roster đều đúng, áp dụng bản gói bất biến:

```sh
python3 ops/challenge_deploy/cli.py apply web.ssti.vault --version 0.1.0 \
  --targets team1,team2,team3,team4 --transport ssh \
  --key ~/.ssh/pool-id-154-management-key --execute
```

Lệnh ghi trạng thái từng VM vào SQLite. Nếu một VM lỗi, các VM đã đổi trong cùng đợt được thử rollback. `rollback_failed` cần xử lý thủ công trước khi chạy đợt khác. Mở trang chi tiết challenge ở admin để đối chiếu bản ghi theo từng VM. Không chạy hai đợt cho cùng challenge cùng lúc; CLI còn dùng khóa local để từ chối đợt trùng.

## 4. Gỡ, khôi phục và hoàn tác

`remove` bỏ phiên bản hiện hành của đúng challenge trên các đích chọn, vẫn giữ release để khôi phục. `restore` lấy lại **đúng phiên bản** trong kho. `rollback` hoán đổi về trạng thái trước gần nhất; nếu trước đó chưa cài, kết quả trở về chưa cài.

```sh
python3 ops/challenge_deploy/cli.py remove web.ssti.vault \
  --targets team1,team2,team3,team4 --transport ssh \
  --key ~/.ssh/pool-id-154-management-key --execute
python3 ops/challenge_deploy/cli.py restore web.ssti.vault --version 0.1.0 \
  --targets team1,team2,team3,team4 --transport ssh \
  --key ~/.ssh/pool-id-154-management-key --execute
python3 ops/challenge_deploy/cli.py rollback web.ssti.vault \
  --targets team1,team2,team3,team4 --transport ssh \
  --key ~/.ssh/pool-id-154-management-key --execute
```

Trước mọi đợt thực tế, tạm dừng round/checker theo quy trình thi, ghi nhận phiên bản đang chạy và backup dữ liệu state/flag riêng. Bộ gói này không sao lưu dữ liệu thí sinh hoặc flags. Sau khi service host và checker động được tích hợp, phải kiểm tra health, put/get qua nhiều tick rồi mới kích hoạt challenge trong ForcAD.

## 5. Kết quả hiện tại và điều kiện nghiệm thu thực địa

- Local: 10 bài unittest đạt; một gói thật từ catalog đã qua `plan → apply → apply lặp → remove → rollback → restore → status` trên hai VM giả lập; inventory pool 154 kiểm đủ 10 host key và OpenSSH đọc config strict thành công.
- CyberRange: chưa thử kết nối, cài agent, chuyển gói hay xác nhận quyền sudo trên VM thật do chưa có VPN trong lượt làm local này.
- Khi có VPN, chạy `preflight`, cài agent trên một VM thử, `status`, `apply` một challenge draft và kiểm tra hash/state, `remove`/`restore`, rồi mở rộng theo roster. Ghi lại `event_id` và kết quả từng VM trong biên bản nghiệm thu.
