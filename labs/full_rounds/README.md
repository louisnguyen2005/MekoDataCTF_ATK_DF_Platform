# MekoDataCTF Full Rounds 10VM

Sandbox có 10 VM đội Kali, một VM Debian `checker` và một router `gateway`. Các đội `team1` đến `team10` dùng dải `10.90.0.11`–`10.90.0.20`. `checker` dùng `10.90.0.30` và router dùng `10.90.0.1`.

| Tệp | Công dụng |
| --- | --- |
| `topology.yml` | Topology CyberRangeCZ và nhóm Ansible `mekoteams` |
| `inventory-mekodatactf-10vm.yml` | Inventory khi chạy Ansible thủ công từ máy có đường tới LAN |
| `provisioning/playbook.yml` | Điểm vào CyberRangeCZ để chuẩn bị cả VM đội và VM checker |
| `provisioning/prepare-meko-teams.yml` | Gói hệ điều hành, cấu hình TCP và tài khoản SSH riêng của các đội |
| `provisioning/prepare-meko-checker.yml` | Môi trường Python, checker và token dịch vụ trên VM checker |
| `app/` | Web MVC, checker lifecycle và dependencies; task Web đang bật là CSRF, path traversal, JWT và backup |
| `round2/crypto_ad/` | Ba dịch vụ TCP Crypto, bộ lưu flag theo tick, checker và dependencies |
| `challenges/` | Runtime Docker Pwn/Rev và Solidity Blockchain; xem trạng thái trong catalog |
| `provisioning/install-meko-web.yml` | Cài app Web và Apache reverse proxy cho vòng 1 |
| `provisioning/round2.yml` | Cài ba systemd services Crypto AD cho vòng 2 |
| `provisioning/install-meko-challenges.yml` | Cài ba dịch vụ Pwn/Rev, file flag theo tick và agent xác thực trên mỗi VM đội |
| `provisioning/round-1-check-meko-boutique.yml` | Kiểm tra `GET /health` trên HTTP 80 và đối chiếu tên đội |
| `provisioning/round-2-check-meko-crypto.yml` | Kiểm tra kết nối TCP trên 9011–9013 |

Giữ tên `topology.yml` và `provisioning/playbook.yml` để CyberRangeCZ tìm đúng tệp. Nền tảng tạo inventory riêng từ topology. [Cấu trúc Sandbox Definition](https://docs.platform.cyberrange.cz/user-guide-advanced/sandboxes/sandbox-definition/) · [Sandbox Provisioning](https://docs.platform.cyberrange.cz/user-guide-advanced/sandboxes/sandbox-provisioning/)

Các play cài đặt chọn trực tiếp `team1` đến `team10` theo tên host, nên chạy được với inventory do Sandbox tạo trước khi đổi tên nhóm. Hai play kiểm tra đối chiếu đủ 10 tên đội trong inventory.

## Chuẩn bị VM

Với inventory thủ công, tài khoản quản trị mặc định là `debian` và cần quyền `become` trên các VM. Nếu cấp SSH riêng cho học viên, đặt `meko_team_public_key` trong `provisioning/host_vars/teamN.yml` cho từng đội. Playbook tạo tài khoản đội với mật khẩu khóa và thêm khóa công khai đã cấp.

```bash
ansible-playbook -i inventory-mekodatactf-10vm.yml provisioning/playbook.yml --list-hosts
ansible-playbook -i inventory-mekodatactf-10vm.yml provisioning/playbook.yml
```

## Cài và kiểm tra dịch vụ

Entry point chính chạy theo thứ tự: chuẩn bị VM đội, cài Web, Crypto và Pwn/Rev, nạp bí mật lên checker, sau đó kiểm tra các cổng. Dịch vụ dùng HTTP 80, TCP 9011–9013 cho Crypto và TCP 31337–31339 cho Pwn/Rev.

```bash
ansible-playbook -i inventory-mekodatactf-10vm.yml provisioning/playbook.yml --list-hosts
ansible-playbook -i inventory-mekodatactf-10vm.yml provisioning/playbook.yml
```

### Kiểm tra khi dùng cổng Full Rounds

Khi cài đặt từ entry point, hai kiểm tra chạy sau bước khởi động dịch vụ. Có thể chạy lại riêng hai playbook này sau khi cập nhật dịch vụ. Boutique cần trả `status: ok`, `service: meko-boutique` và `team` bằng tên VM tại `/health`. Crypto được kiểm tra từng cổng TCP.

```bash
ansible-playbook -i inventory-mekodatactf-10vm.yml provisioning/round-1-check-meko-boutique.yml
ansible-playbook -i inventory-mekodatactf-10vm.yml provisioning/round-2-check-meko-crypto.yml
```

Mỗi đội nhận cấu hình Crypto, mật khẩu nhân viên Web và token flag agent riêng. Ansible giữ secrets trong file root-only trên VM checker và không ghi chúng vào Git. Pwn/Rev chạy trong container riêng cho mỗi VM đội, có mạng nội bộ, cổng gateway cố định, file flag không đọc được từ shell host của đội và PUT/GET qua checker. Blockchain còn thiếu RPC deployment/observer.
