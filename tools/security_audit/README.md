# Kiểm định an toàn MekoDataCTF

`audit.py` tạo một thư mục bằng chứng riêng cho mỗi lần chạy: `results.json`,
`summary.md`, `results.sha256` và log của các lệnh được chọn. Script kiểm tra
source, cấu hình đã phân giải, host, container hoặc một đích được chỉ định.
Không đổi cấu hình, không nộp flag thật, không tải mã độc, không chạy fork bomb,
không phát lưu lượng DDoS và không quét cả dải mạng.

## Kiểm tra hiện tại mà không truy cập `labs/full_rounds`

Từ thư mục gốc repo trên PowerShell:

```powershell
# Trạng thái cổng TCP trên máy cục bộ, bảo vệ HTTP và ClamAV; mỗi lần chạy có log riêng.
node tools/security_audit/verify_current_security.js

# Chỉ kiểm tra mạng cục bộ; ví dụ kỳ vọng cổng database không mở.
node tools/security_audit/verify_current_security.js --only network --network-host 127.0.0.1 --ports 3000,18080,3310,3306,5432 --expect-closed 3306,5432

# Chỉ kiểm tra HTTP: CSRF, phiên nộp flag, body limit, giới hạn ForcAD.
node tools/security_audit/verify_current_security.js --only http --website http://127.0.0.1:3000 --forcad http://127.0.0.1:18080

# Chỉ kiểm tra cổng quét malware và phản ứng của clamd với mẫu sạch/EICAR.
node tools/security_audit/verify_current_security.js --only malware

# Chỉ định thư mục log của lần chạy.
node tools/security_audit/verify_current_security.js --output artifacts/security-validation/manual-run
```

Script mới chỉ đọc/call `platform/MekoDataCTF_Website`, ForcAD HTTP và các cổng
TCP được chỉ định; không đọc, sửa hoặc chạy code trong `labs/full_rounds`.
Mỗi lần chạy tạo `results.json`, `summary.txt`, `SHA256SUMS.txt` dưới
`artifacts/security-validation/<thời-điểm>`. Mẫu EICAR là mẫu thử an toàn, không
phải malware thật. Nhóm HTTP gửi một số request vô hại tới localhost; chỉ đổi
`--website`, `--forcad` hoặc `--network-host` sang máy bạn được phép kiểm tra.
`--expect-closed` là kỳ vọng do người chạy đặt, không phải chính sách mặc định
của dự án. Đặt `--output` thành đường dẫn mới cho mỗi lần chạy để giữ log cũ.
Máy chưa chạy `clamd` sẽ cho kết quả malware `NOT_VERIFIED`.

## Chạy

Từ gốc repo:

```bash
# Rà source và tạo báo cáo ngay, không gửi gói mạng.
python3 tools/security_audit/audit.py

# Phân giải Compose: CPU, RAM, PID, quyền và xoay log; không cần Docker daemon.
python3 tools/security_audit/audit.py --compose-controls

# Đọc HostConfig của container ForcAD đang chạy; không chạy tải thử.
python3 tools/security_audit/audit.py --compose-controls --runtime-controls

# Truy vấn advisory cho dependency production của Website; không sửa lockfile.
python3 tools/security_audit/audit.py --dependency-audit

# Kiểm tra HTTP ở môi trường thử nghiệm.
python3 tools/security_audit/audit.py \
  --website http://127.0.0.1:3000 \
  --forcad http://127.0.0.1:18080

# Chỉ trên bản diễn tập: thêm 2 request Website và 5 request ForcAD có trần.
python3 tools/security_audit/audit.py \
  --website http://127.0.0.1:3000 \
  --forcad http://127.0.0.1:18080 --http-probes

# Thêm 11 lần đăng nhập sai vào một tài khoản không tồn tại để chứng minh giới hạn.
python3 tools/security_audit/audit.py \
  --website http://127.0.0.1:3000 --bruteforce

# Quan sát một host và các cổng được chọn; nmap cần có sẵn trên máy chạy.
python3 tools/security_audit/audit.py \
  --network-target 10.90.0.11 --ports 22,80,3306 \
  --expect-closed 3306

# Chạy bộ test đã có của website và các lab; ghi toàn bộ kết quả.
python3 tools/security_audit/audit.py --challenge-tests --python /path/to/venv/bin/python

# Quan sát host cục bộ, không dùng sudo và không thay đổi firewall.
python3 tools/security_audit/audit.py --host-controls

# Tự kiểm tra runner bằng HTTP server chỉ lắng nghe loopback.
python3 -m unittest discover -s tools/security_audit -p 'test_*.py' -q
```

`--network-target` phải là một máy thuộc phạm vi bạn quản lý. `--ports` giới hạn
tối đa 32 cổng TCP; script dùng `nmap -sT -Pn -n` với một lần thử và timeout 20
giây. `--expect-closed` chỉ đánh dấu PASS khi đúng các cổng đã khai báo ở trạng
thái `closed` hoặc `filtered`. Để chứng minh chính sách firewall, chạy từ đúng
phía mạng của đội thi, ghi lại IP nguồn, đích và thời điểm, rồi đối chiếu với
quy tắc trên host. Kết quả `ping` chỉ là quan sát ICMP.

`--http-probes` gửi một request nộp flag rỗng khi chưa đăng nhập và một form
205 KiB tới Website; tới ForcAD nó gửi bốn danh sách flag rỗng dùng cùng một
token sai ngẫu nhiên, rồi một body 11 KiB với token sai khác. Chạy trên bản
diễn tập: request vẫn xuất hiện trong access log và battle log. Không dùng tài
khoản, mật khẩu, cookie, token đội hoặc flag thật trong lệnh.

Các suite Python cần Flask, pytest, PyYAML, ecdsa và pycryptodome. Ví dụ môi
trường cô lập: `python3 -m venv /tmp/meko-audit-venv` rồi chạy
`/tmp/meko-audit-venv/bin/python -m pip install -r labs/meko_boutique/requirements-dev.txt PyYAML ecdsa pycryptodome`.
Suite Meko Boutique hiện chạy `test_round_schedule.py`; những test legacy khác
tham chiếu `labs/meko_boutique/sandbox/app`, thư mục không có trong checkout này.

## Cách đọc bằng chứng

- `SOURCE_PRESENT`: mã/cấu hình có biện pháp này; **chưa chứng minh** bản triển
  khai đang dùng đúng phiên bản đó.
- `PASS`: phép thử giới hạn đã thấy kết quả mong đợi ở đúng thời điểm và đích ghi
  trong báo cáo. Không suy rộng sang mọi host hay mọi loại tấn công.
- `OBSERVED`: số liệu thô, chưa đặt kỳ vọng pass/fail.
- `NOT_VERIFIED`: thiếu chứng cứ hoặc công cụ. Không được diễn đạt thành "đã chặn".
- `FAIL`/`ERROR`: kết quả không như mong đợi hoặc không chạy được. Xem log và
  điều tra trước khi dùng báo cáo để trình bày.

Mã thoát `0` chỉ có nghĩa lần chạy không có `FAIL`/`ERROR`; không phải chứng
nhận hệ thống an toàn. Một lần chạy chỉ rà source cũng có thể thoát `0` dù nhiều
mục `NOT_VERIFIED`.

`results.sha256` ghi SHA-256 của mọi tệp bằng chứng trong lần chạy, trừ chính
manifest. Chạy `sha256sum -c results.sha256` trong thư mục lần chạy. Hash phát
hiện thay đổi sau khi tạo, nhưng không thay thế chữ ký số hoặc nơi lưu bất biến.
Báo cáo lưu SHA-256 của các tệp source được tham chiếu.
Thư mục lần chạy được tạo với quyền `0700`; các tệp mới dùng umask `077`.

## Phạm vi và giới hạn

- Website: kiểm tra source của CSRF, throttling, header/cookie, proxy nộp flag;
  kiểm tra HTTP trang đăng nhập và một request CSRF sai. `--bruteforce` chỉ thử
  một tài khoản không tồn tại, tối đa 11 lần, rồi dừng khi gặp HTTP 429.
- ForcAD: kiểm tra source receiver và nginx; một request với token ngẫu nhiên
  không hợp lệ và danh sách flag rỗng để xác nhận từ chối. Không ghi token thật.
- `--http-probes`: kiểm tra Website trả 401 khi chưa có phiên và 413 khi form
  vượt parser 200 KiB. ForcAD thử token sai lặp lại với trần bốn request để
  quan sát 429, rồi một body 11 KiB để quan sát 413. URL trỏ thẳng backend có
  thể bỏ qua Nginx; kết quả phải gắn với đúng topology.
- `--compose-controls`: đọc cấu hình Compose sau mở rộng anchor và biến môi
  trường; chỉ ghi giới hạn tài nguyên/quyền, không ghi biến môi trường.
  `SOURCE_PRESENT` chưa chứng minh container được recreate. `--runtime-controls`
  xem giới hạn thực tế của container ForcAD đang chạy.
- `--host-controls`: đọc socket, nftables, fail2ban, phiên bản clamscan và hai
  sysctl của máy chạy script. Chạy ngay trên VM tương ứng để đối chiếu với
  playbook; thiếu quyền đọc nftables được ghi `NOT_VERIFIED`.
- `--dependency-audit`: hỏi npm registry về `package-lock.json` của Website,
  ghi số lượng, package và URL advisory, không ghi toàn bộ JSON hoặc biến môi
  trường. Advisory là tín hiệu cần rà soát đường gọi và bản vá, chưa chứng minh
  package đang bị khai thác trong ứng dụng.
- Lab: ghi dấu source của cơ chế giới hạn đăng nhập/fail2ban và chạy các bộ test
  hiện có khi chọn `--challenge-tests`. Các lỗ hổng có chủ đích của challenge
  không phải lỗi bảo vệ hạ tầng; kết quả test chỉ chứng minh hành vi lab.
- Upload writeup và bằng chứng sự cố: Website gọi `clamd` trước khi lưu và từ chối
  khi phát hiện mã độc hoặc scanner lỗi. Bước kiểm tra phần mở rộng, magic bytes
  và dung lượng vẫn được giữ. Source chỉ chứng minh đường gọi; cần kiểm tra
  `clamd`, chữ ký và phản hồi HTTP trên đúng máy Website để xác nhận vận hành.
  `--host-controls` chỉ ghi sự có mặt của `clamscan` trên máy đang audit.
- Firewall, DDoS, quét mạng và mã độc trên VM cần phép đo từ đúng network segment,
  log thiết bị bảo vệ và kiểm tra bản triển khai. Source hoặc một phép ping không
  đủ làm chứng cứ cho các tuyên bố đó.
- `pids_limit` và `TasksMax` là trần process/task cho container/service tương
  ứng; không chứng minh mọi tiến trình trên host chống được fork bomb. Tắt phản
  hồi ping không chặn quét TCP. HTTP rate limit không bảo đảm chống bão hòa
  đường truyền hay SYN flood lớn.
- Bộ đếm giới hạn Website nằm trong RAM từng process. Nếu triển khai nhiều
  worker hoặc instance, cần bộ đếm chung hoặc giới hạn ở reverse proxy.

## Nghiệm thu thực tế

1. Trên máy BTC: chạy `--compose-controls --runtime-controls --host-controls`.
   Khi Docker daemon sẵn sàng, kiểm tra `docker compose exec -T nginx nginx -t`
   riêng. Script không thay đổi container.
2. Trên VM đội: chạy `--host-controls`; đối chiếu `systemctl show apache2 -p
   CPUQuotaPerSecUSec -p MemoryMax -p TasksMax` và `fail2ban-client status sshd`
   với playbook, nhật ký và phiên bản triển khai.
3. Từ mạng đội và mạng quản trị: chạy `--network-target` với cổng cho phép/chặn.
   Đối chiếu `nft list ruleset`, ACL switch và access log; xác nhận challenge
   vẫn truy cập được từ các đội.
4. Trên bản diễn tập: chạy live HTTP và tùy chọn `--http-probes`/`--bruteforce`.
   Đối chiếu log Nginx, Website, ForcAD cùng mốc UTC và kiểm tra 401/413/429.
5. Điều tra mọi `FAIL`, `ERROR`, `NOT_VERIFIED`. Chỉ kết luận trên host, phiên
   bản, route và thời điểm đã đo.

Tài liệu đối chiếu: [Docker Compose services](https://docs.docker.com/reference/compose-file/services/),
[Docker resource constraints](https://docs.docker.com/engine/containers/resource_constraints),
[Nginx `limit_req`](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html),
[OWASP WSTG authentication lockout](https://wstg.owasp.org/latest/4-Web_Application_Security_Testing/04-Authentication/03-Weak_Lock_Out_Mechanism/).

Giữ thư mục bằng chứng ở nơi chỉ BTC truy cập; log host có thể chứa địa chỉ nội
bộ. Không đưa cookie, mật khẩu, token đội hay flag thật vào tham số lệnh.
