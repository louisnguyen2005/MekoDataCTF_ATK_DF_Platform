**QUY TRÌNH TỔNG QUÁT CÀI ĐẶT, CẤU HÌNH VÀ TỔ CHỨC BÀI THI ATTACK/DEFENSE**

Tài liệu phục vụ báo cáo hệ thống MekoDataCTF tích hợp CyberRangeCZ và ForcAD. Ngày đối chiếu mã nguồn: 07/11/2026.

**1. Mục đích và phạm vi**

Quy trình mô tả việc đưa mã nguồn dự án vào vận hành, xác định danh sách đội từ website, tạo môi trường bài thi trên CyberRangeCZ, kết nối cơ chế chấm của ForcAD và tổ chức một lượt thi. Quy trình phân biệt việc cài nền tảng một lần với việc cấu hình riêng cho mỗi bài và việc bật lại hệ thống đã cài.

Phạm vi khảo sát bao gồm website, engine ForcAD, các Docker/CLI khởi tạo, collector, thư viện cấu hình, bốn thư mục lab, provisioning, checker, công cụ hỗ trợ và tài liệu liên quan. File nhị phân, cache, dependency bên thứ ba đã cài, dữ liệu trình duyệt, bản dump và credential không được coi là mã nguồn ứng dụng cần phân tích để mô tả quy trình.

Các kết luận dựa trên cấu trúc và mã nguồn; không xác nhận trạng thái hoạt động hiện tại của container hoặc pool. Tài liệu không phải biên bản nghiệm thu triển khai thật.

CyberRangeCZ và cloud phục vụ VM được giả định đã được đơn vị cung cấp. Repository này chứa gói định nghĩa sandbox và phần tích hợp, không chứa một bộ triển khai hoàn chỉnh thay thế việc cài cụm CyberRangeCZ/OpenStack từ đầu. Người triển khai cần tài khoản, địa chỉ Portal và quyền cấp phát tài nguyên tương ứng.

Việc viết câu chuyện đề thi, xây dựng lỗ hổng, lời giải và thuật toán kiểm tra riêng không thuộc quy trình tái sử dụng. Các thành phần đó là đầu vào do tác giả bài cung cấp; quy trình chỉ quy định cách đóng gói, cài đặt, kết nối và nghiệm thu chúng.

**2. Kiến trúc và vai trò các thành phần**

| Thành phần | Nơi thực thi | Vai trò |
|---|---|---|
| Website MekoDataCTF | Node.js trên máy vận hành | Đăng ký đội, quản trị thông tin giải, nộp flag, hiển thị điểm |
| ForcAD | Container Docker trên máy vận hành | Quản lý đội/task, điều phối tick, gọi checker, quản lý flag và tính điểm |
| Collector | Python trên máy vận hành, ngoài Docker | Đọc yêu cầu chấm trong thư mục chia sẻ và gọi agent qua SSH |
| CyberRangeCZ | Nền tảng cyber range được cung cấp | Quản lý định nghĩa, pool, cấp phát VM/mạng và thực hiện provisioning |
| VM đội | Bên trong sandbox | Chạy dịch vụ bài thi và cung cấp môi trường cho đội |
| VM checker | Bên trong sandbox, khi mô hình bài dùng cầu nối hiện tại | Nhận yêu cầu từ collector, kiểm tra/đặt/đọc flag trên dịch vụ đội |

```text
Đội thi → Website → ForcAD → Wrapper checker → thư mục JSON dùng chung
                         ↑                              ↓
                   Kết quả chấm                 Collector trên máy vận hành
                         ↑                              ↓ SSH
                         └────────────── Agent trên VM checker
                                                    ↓ HTTP
                                               Dịch vụ VM đội
```

Website có SQLite riêng; ForcAD có PostgreSQL/Redis và hàng đợi RabbitMQ; ứng dụng lab có dữ liệu riêng theo cách cài của bài. Đây là những kho dữ liệu khác nhau, được liên kết qua cấu hình/API chứ không tự chia sẻ bảng đội.

**3. Nguyên tắc phân loại tái sử dụng**

| Ký hiệu | Phân loại | Ý nghĩa |
|---|---|---|
| **T** | **Tái sử dụng** | Dùng lại phần mềm, cơ chế hoặc trình tự đã có, trong phạm vi giao thức được hỗ trợ |
| **C** | **Tái sử dụng khung, phải cấu hình/chỉnh sửa** | Giữ cấu trúc nhưng thay thông số, ánh xạ hoặc phần mã phụ thuộc triển khai |
| **M** | **Không tái sử dụng nguyên trạng; phải tạo/cung cấp riêng** | Nội dung đề, tài nguyên và dữ liệu riêng phải được chuẩn bị cho đề hoặc lượt thi mới |

Phân loại M không có nghĩa phải viết lại mọi dòng code hoặc xóa hồ sơ cũ. Có thể dùng lại source đã nghiệm thu khi tổ chức lại cùng bài. Tuy nhiên, danh sách đội, credential, môi trường và dữ liệu khởi đầu phải được xác nhận đúng cho lượt mới; dữ liệu kết quả cũ phải được lưu riêng.

```text
atk_def_platform/
├── platform/                                      nền tảng chung
│   ├── MekoDataCTF_Website/                        T: ứng dụng website
│   │   ├── .env                                   C: cấu hình nơi chạy
│   │   ├── scripts/export-lab-teams.js             T: cơ chế xuất đội
│   │   └── services/forcadSync.js                  T: cơ chế đồng bộ token
│   └── ForcAD-demo/
│       ├── docker-compose.yml                     T/C: nền tảng; đổi nếu đổi hạ tầng
│       ├── config.yml                             C: thiết lập ban đầu
│       ├── collect_checker.py                     T: nhánh RPC theo lab.json
│       ├── backend/lib/storage/lab_profile.py      C: cấu hình từng bài
│       ├── front/public/round-control.js          C: lựa chọn bài trên dashboard
│       └── checkers/<ma-bai>/
│           ├── common.py                          T: giao vận tương thích
│           ├── <task>.py                          C: wrapper chọn task
│           └── rpc/                               M: dữ liệu tạm của lượt chạy
├── shared/labconfig.py                             T: đọc cấu hình và dựng SSH
├── labs/
│   ├── _template/                                 T: mẫu cấu trúc
│   └── <ma-bai>/
│       ├── lab.json                               C: đội, IP, task, agent, SSH
│       ├── sandbox/
│       │   ├── topology.yml                       C: máy, mạng, tài nguyên
│       │   ├── provisioning/                      C: quy trình cài theo bài
│       │   ├── app/                               M: nội dung ứng dụng đề khác
│       │   └── checker/                           M: logic kiểm tra đề khác
│       ├── service/                               M/C: nếu bài có bộ deploy/reset riêng
│       ├── docs/                                  M/C: nội dung riêng, dùng lại bố cục
│       └── tests/                                 M/C: kiểm thử nghiệp vụ riêng
├── ops/<moi-truong>/                               M: bộ truy cập đúng môi trường
├── tools/                                         công cụ phụ trợ, không bắt buộc chạy thi
├── models/                                        mô hình thiết kế, không phải service
├── assets/                                        tài nguyên tham chiếu
└── artifacts/                                     bản xuất/bản phát hành, không mặc định là source chạy
```

Cây trên là cấu trúc tổng quát, không yêu cầu mọi lab đều có `service/`, `docs/` và `tests/` cùng vị trí. Không phải toàn bộ nội dung `shared/` đều độc lập với bài: `shared/service-checker` hiện chứa logic ServiceDesk.

**4. Quy trình triển khai tổng quát**

```text
CÀI NỀN TẢNG MỘT LẦN
1. Chuẩn bị điều kiện → 2. Cài website → 3. Cài ForcAD

CHUẨN BỊ MỖI BÀI/ĐỢT THI
4. Chốt đội trên website và tạo cấu hình bài
 → 5. Tiếp nhận nội dung bài
 → 6. Cấu hình topology và provisioning
 → 7. Đăng ký định nghĩa, tạo pool và cấp phát sandbox
 → 8. Cấu hình SSH và kết nối Meko
 → 9. Đăng ký adapter/profile ForcAD
 → 10. Chuẩn bị cuộc thi, đồng bộ đội và chạy collector
 → 11. Thi thử, nghiệm thu
 → 12. Mở thi, lưu kết quả và thu hồi/tái tạo khi cần
```

**Bước 1. Chuẩn bị điều kiện triển khai**

Đầu vào là mã nguồn dự án, máy vận hành và quyền sử dụng cyber range. Người triển khai chuẩn bị Node.js/npm, Python, OpenSSH Client, Docker Desktop chạy container Linux và kết nối quản trị đến CyberRangeCZ. CLI ForcAD hiện được hướng dẫn dùng môi trường Python 3.11. Phiên bản Node phải tương thích dependency thực tế, gồm thư viện native `better-sqlite3`; không chỉ dựa vào điều kiện tối thiểu ghi trong `package.json`.

Các điều kiện cloud cần xác nhận gồm image, management user, flavor, quota CPU/RAM/disk, mạng, đường tới kho package và phương thức SSH/GUI sẽ cấp cho đội. Không giả định image hoặc subnet trong lab mẫu dùng được ở mọi cloud.

Kết quả: bộ công cụ được cài, Docker engine hoạt động, người triển khai có thông tin Portal và phạm vi tài nguyên. Phân loại: T đối với yêu cầu/cách kiểm tra; C đối với địa chỉ, tài nguyên và chính sách mạng; M đối với credential được cấp cho môi trường mới. Chỉ bật lại cùng môi trường không cần xin bộ credential mới.

**Bước 2. Cài đặt website quản lý và đăng ký đội**

Tại thư mục website, cài dependency, tạo `.env` từ mẫu nếu chưa có, khai tài khoản BTC, session secret, cổng và `FORCAD_URL`. Sau đó seed tài khoản ban đầu và chạy ứng dụng.

```powershell
Set-Location 'C:\Users\Admin\Desktop\MekoData_Ky\atk_def_platform\platform\MekoDataCTF_Website'
npm install
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Sửa `.env` trước khi chạy:

```powershell
npm run seed
npm start
```

Website khởi tạo SQLite/schema qua mã ứng dụng. Địa chỉ local mặc định là `http://localhost:3000`, quản trị tại `/admin`, giao diện thi tại `/scoreboard`. Tài khoản BTC lấy từ cấu hình đã seed. Nếu terminal đang chạy `npm start`, mở terminal mới để làm việc khác.

Kết quả: website hoạt động, BTC đăng nhập và quản lý đăng ký được. Phân loại: T đối với code website, quản lý đội và hiển thị; C đối với `.env`; M đối với nội dung giải và hồ sơ đội của giải mới. Không xóa database cũ như một thao tác cài đặt thông thường. Không seed lại mỗi lần bật máy vì có thể cập nhật tài khoản theo `.env`.

**Bước 3. Cài đặt engine ForcAD và giao diện điều khiển**

Chỉ trên bản chưa thiết lập, chuẩn bị `config.yml`, cài dependency CLI và chạy setup để sinh cấu hình storage/env. Với bản đã có dữ liệu, giữ cấu hình đã bàn giao, không sinh lại mật khẩu storage một cách tùy tiện.

```powershell
Set-Location 'C:\Users\Admin\Desktop\MekoData_Ky\atk_def_platform\platform\ForcAD-demo'
py -3.11 -m pip install -r cli/requirements.txt
if (!(Test-Path config.yml)) { Copy-Item config.yml.example config.yml }
```

Hoàn thiện cấu hình rồi, chỉ khi chưa setup, chạy:

```powershell
py -3.11 control.py setup
```

Setup có thể tạo tài khoản ForcAD và các file env cho PostgreSQL, Redis, RabbitMQ, admin API. Tài khoản này khác tài khoản BTC website. `config.yml.example` chứa đội/task mẫu; phải kiểm tra trước khi khởi tạo một database mới. Sửa YAML về sau không tự thay đội/task đã lưu trong database.

Trên bản source chưa có frontend build, dựng giao diện trước khi build nginx vì Dockerfile có `COPY front/dist`:

```powershell
Set-Location 'C:\Users\Admin\Desktop\MekoData_Ky\atk_def_platform\platform\ForcAD-demo\front'
npm install
npm run build
Set-Location ..
docker compose up -d --build
docker compose ps -a
docker compose exec -T postgres pg_isready -U forcad
```

Đợi database và initializer hoàn tất rồi cài schema điều khiển:

```powershell
docker compose exec -T ticker python /app/scripts/setup_round1.py
```

Initializer hiện tự khởi tạo database khi nhận thấy chưa được khởi tạo; không chạy reset thủ công để thay cho thao tác bật hệ thống. Lệnh schema không bắt đầu lượt thi. Dashboard mặc định tại `http://127.0.0.1:18080/`.

Kết quả: storage, worker, API, scheduler và dashboard sẵn sàng. Phân loại: T đối với engine và cơ chế Docker; C đối với cấu hình nơi chạy; M đối với trạng thái điểm/flag riêng của một lượt mới. Nền tảng được cài một lần và dùng qua nhiều bài.

**Bước 4. Xác định số lượng, tên đội và tạo cấu hình bài từ website**

BTC chốt danh sách đội đăng ký trước khi quyết định số VM đội. Mỗi đội cần tên hiển thị và tên kỹ thuật duy nhất. Website dùng trường “Tên đội trên ForcAD” nếu được khai; nếu trống sẽ dùng slug tên đội. Cần tránh tên trùng/không hợp lệ.

Lập bảng ánh xạ gồm đội website, tên ForcAD, hostname/alias SSH và IP dự kiến. Quy ước mới nên dùng tên kỹ thuật làm tên VM; lab cũ có tên VM khác thì khai rõ trường `host`.

Tạo thư mục `labs/<ma-bai>/`, chép mẫu `lab.json`, đặt `name` đúng mã bài và khai danh sách task. Công cụ website có thể xuất đội vào file đã tồn tại. Ví dụ với mã bài chưa tồn tại `round2`, sau khi tạo file cấu hình:

```powershell
Set-Location 'C:\Users\Admin\Desktop\MekoData_Ky\atk_def_platform\platform\MekoDataCTF_Website'
npm run export:lab -- --subnet 10.90.0 --start 11
npm run export:lab -- --write round2 --subnet 10.90.0 --start 11
```

Lệnh đầu xem trước, lệnh sau ghi mục `teams`. Công cụ hiện lấy toàn bộ đội trong database, sắp theo ID và gán IP tuần tự; chưa có bộ lọc đội được duyệt cho từng bài. Vì vậy cần kiểm tra đầu ra khớp danh sách chốt. Công cụ không tạo VM, không sửa topology và không tạo đội ForcAD.

Kết quả: bảng đội–VM–IP và cấu hình lab ban đầu. Phân loại: T đối với chức năng đăng ký/export và mẫu cấu trúc; C đối với `lab.json`; M đối với danh sách đội cho đợt khác. Bước này phải đi trước việc cấu hình số máy của đề.

**Bước 5. Tiếp nhận và tổ chức gói nội dung bài thi**

Tác giả bài cung cấp ứng dụng/dịch vụ, dữ liệu khởi đầu, checker, các task, yêu cầu tài nguyên, hướng dẫn thí sinh và tiêu chí nghiệm thu. Người triển khai đặt những thành phần đó vào cấu trúc lab phù hợp và xác định phiên bản sẽ sử dụng.

Ứng dụng đặt trong `sandbox/app/` nếu triển khai bằng provisioning; logic kiểm tra đặt trong `sandbox/checker/`. Nếu dùng kiến trúc như Round 1, dịch vụ thi và công cụ deploy/reset có thể nằm trong `service/`. Không chép dữ liệu runtime, flag, kết quả thi hoặc bản vá của đội sang gói đầu vào sạch.

Giao thức đầu vào/đầu ra của checker phải được xác định để tích hợp engine: cách gọi `check`, `put`, `get`, thông tin vị trí flag, trạng thái và thông điệp trả về. Không coi checker health độc lập hoặc một CLI tự viết là mặc nhiên tương thích ForcAD.

Kết quả: gói nội dung đã xác định phiên bản và yêu cầu tích hợp. Phân loại: T đối với cách tổ chức/tiếp nhận; C đối với bố cục tài liệu/test; M đối với kịch bản, lỗ hổng, dữ liệu nghiệp vụ, lời giải và logic checker của đề khác. Việc sáng tác những nội dung này nằm ngoài quy trình tái sử dụng.

**Bước 6. Cấu hình topology và quy trình cài trên VM**

Từ danh sách đội ở bước 4 và yêu cầu bài ở bước 5, khai `sandbox/topology.yml`: VM, router, mạng, IP, image, flavor và nhóm máy. Với mô hình cầu nối hiện tại, cần VM checker có đường mạng tới dịch vụ các đội; một lab khác chưa có máy này phải thiết kế bổ sung hoặc chọn kiến trúc tích hợp khác.

Trong `provisioning/`, khai các bước cài runtime/package, chép source, tạo thư mục dữ liệu, sinh cấu hình, tạo tài khoản/quyền, cài systemd hoặc cơ chế chạy tương ứng, cài agent và kiểm tra dịch vụ sau cài. Tài khoản SSH quản trị cần chạy được lệnh agent không tương tác; tài khoản thí sinh được cấp quyền đúng theo mô hình giải.

| Nhóm cấu hình | Thông tin phải chuẩn bị riêng |
|---|---|
| VM và mạng | Số đội, hostname, IP, subnet, router, image/flavor |
| Ứng dụng | Runtime, cổng, source, service name, dữ liệu, biến môi trường |
| Checker | Agent path, task, URL/IP đích, credential cần dùng, timeout |
| Truy cập | Tài khoản đội, quyền sửa/restart, SSH/GUI, thông tin quản trị |
| Kiểm tra sau cài | Health, danh tính đội, kết nối checker–đội và kết nối chéo theo luật |

Đối với playbook Meko Boutique, thay đội không chỉ là sửa `lab.json`: cần đối chiếu `topology.yml`, bảng biến, các `hosts:` trong playbook, điều kiện đủ ba đội và `Match User` trong `trainee-access.yml`, template checker và task kiểm tra mẫu. Fashion Shop V2 còn có cấu hình desktop/VNC riêng; đây là nhánh tùy chọn phụ thuộc nhu cầu GUI, không phải yêu cầu của mọi đề.

Kết quả: Sandbox Definition đủ cấu hình để tạo và cài môi trường. Phân loại: T đối với cơ chế IaC/Ansible; C đối với topology, playbook và template; M đối với package/cấu hình nghiệp vụ không tương thích khi thay ứng dụng. Chỉ dùng nguyên playbook khi đã xác minh toàn bộ giả định vẫn đúng.

**Bước 7. Đăng ký Sandbox Definition và cấp phát môi trường trên CyberRangeCZ**

Đưa nội dung thư mục `sandbox/` thành gốc repository định nghĩa, để `topology.yml` và `provisioning/` nằm ngay gốc. Trên Portal, tạo Sandbox Definition từ Git URL và revision, tạo pool từ định nghĩa đó và allocate số sandbox cần dùng. Theo dõi các giai đoạn cấp phát hạ tầng, cấu hình mạng và provisioning. Cấu trúc định nghĩa được mô tả trong [tài liệu Sandbox Definition](https://docs.platform.cyberrange.cz/user-guide-advanced/sandboxes/sandbox-definition/).

Số sandbox được chọn theo cách tổ chức: một sandbox có thể chứa nhiều VM đội cùng LAN. Không đồng nhất số đội với kích thước pool. Pool gắn với revision lúc tạo; nếu cần dựng phiên bản định nghĩa mới thì tạo pool mới theo [tài liệu Pool](https://docs.platform.cyberrange.cz/user-guide-basic/sandbox-agenda/pool/). Source Git thay đổi không tự cập nhật VM đang chạy.

Kết quả: sandbox được cấp phát, provisioning hoàn tất và máy/dịch vụ khớp cấu hình. Phân loại: T đối với thao tác và cơ chế cấp phát; C đối với URL/revision/kích thước pool; M đối với môi trường mới khi cần cách ly đề/lượt thi. Cùng một đề có thể tái sử dụng VM sau khi được phục hồi và nghiệm thu, không mặc định bắt buộc tạo VM mới mỗi lần bật máy.

**Bước 8. Cấu hình kết nối quản trị và hoàn thiện lab.json**

Tải bộ management SSH access đúng môi trường, lưu trong `ops/<moi-truong>/`. Kiểm tra key, `IdentityFile`, known-hosts, gateway/ProxyJump và đường dẫn thực tế. Hoàn tất xác minh host key và thử SSH không tương tác từ máy vận hành tới checker. Tách quyền quản trị với quyền người chơi theo [tài liệu Sandbox Access](https://docs.platform.cyberrange.cz/user-guide-advanced/sandboxes/sandbox-access/).

Hoàn thiện cấu hình lab:

| Trường | Ý nghĩa |
|---|---|
| `name` | Mã bài, khớp thư mục adapter mà collector sẽ dùng |
| `tasks` | Danh sách task mà collector được phép chuyển tiếp |
| `teams` | Tên kỹ thuật, IP, hostname/alias SSH của các đội |
| `ssh_config` | Bộ truy cập đúng môi trường |
| `checker_host` | Alias SSH của VM checker |
| `agent_command` | Lệnh chạy agent và file cấu hình trên VM |
| `agent_timeout` | Hạn xử lý agent; phải tương thích các lớp timeout khác |

Ví dụ kiểm tra từ gốc workspace, thay `<moi-truong>` bằng thư mục thực:

```powershell
Set-Location 'C:\Users\Admin\Desktop\MekoData_Ky\atk_def_platform'
ssh -F '.\ops\<moi-truong>\management-config' -o BatchMode=yes checker 'hostname'
```

Kết quả: máy vận hành gọi được agent; checker tới được dịch vụ đội. Phân loại: T đối với loader và cơ chế SSH; C đối với cấu hình kết nối/lệnh agent; M đối với bộ truy cập của môi trường khác. Không phát management access của BTC cho thí sinh.

**Bước 9. Đăng ký bài thi và giao diện checker trên ForcAD**

Tạo `platform/ForcAD-demo/checkers/<ma-bai>/`, đặt lớp giao vận và wrapper từng task. Với giao thức hiện tại, `common.py` có thể dùng lại để ghi/đọc RPC JSON; wrapper chỉ chọn tên task. Logic xử lý nghiệp vụ vẫn nằm ở checker của bài. Wrapper cần shebang đúng, xuống dòng LF, quyền thực thi, và thư mục RPC cần cho phép worker ghi; worker Celery hiện chạy bằng user `nobody`.

Thêm profile vào `backend/lib/storage/lab_profile.py`: mã bài, tiêu đề, prefix checker, task, đội/IP, hostname, chính sách tạo đội, định dạng flag và lịch tick. Các giá trị phải khớp `lab.json` và môi trường đã provision. Hiện profile và lab config chưa tự sinh từ một nguồn duy nhất.

Nếu dùng dashboard để chọn bài mới, chỉnh `front/public/round-control.js` để thêm nút, gắn đúng mã bài, cập nhật nhãn và điều kiện ẩn/hiện. Dựng lại frontend và nạp lại backend liên quan trước khi tổ chức thi. Đây là thay đổi mã/cấu hình, chưa có màn hình thêm bài hoàn toàn tự động.

Kết quả: engine nhận diện được bài, task, đội và cách gọi checker. Phân loại: T đối với giao vận và vòng đời hiện hỗ trợ; C đối với wrapper/profile/dashboard; M đối với adapter nghiệp vụ nếu checker mới không theo giao thức cũ.

**Bước 10. Chuẩn bị cuộc thi, đồng bộ đội và chạy collector**

Trước khi chuyển bài trên cùng database, hoàn tất dừng và lưu hồ sơ cuộc thi trước. Chọn đúng profile để chuẩn bị: backend tạo/đăng ký task và kích hoạt đội tương ứng. Nếu profile cho tự tạo đội, đội thiếu được nhận diện theo IP; nếu không, cần tạo đủ đội trước. Kiểm tra lại tên/IP vì cơ chế hiện không tự sửa mọi trường của đội cũ ở cùng IP.

Trên website, ánh xạ tên kỹ thuật của từng đội với đội ForcAD rồi đồng bộ token. Website có cơ chế tự đồng bộ; CLI hỗ trợ xem trước hoặc ghi ngay:

```powershell
Set-Location 'C:\Users\Admin\Desktop\MekoData_Ky\atk_def_platform\platform\MekoDataCTF_Website'
npm run sync:forcad
npm run sync:forcad -- --apply
```

CLI đồng bộ không tạo đội hoặc VM thiếu. Token website/ForcAD là token nhận diện đội và nộp flag, không phải SSH credential hay credential nội bộ checker.

Trong terminal riêng, chọn lab và chạy collector, ví dụ với bài hiện có Meko Boutique:

```powershell
Set-Location 'C:\Users\Admin\Desktop\MekoData_Ky\atk_def_platform'
$env:MEKO_LAB = 'meko_boutique'
py -3.11 platform/ForcAD-demo/collect_checker.py
```

Giữ terminal hoạt động; không chạy trùng collector cho cấu hình này. Nếu không đặt `MEKO_LAB`, chương trình mặc định dùng `round1`. Collector đọc cấu hình lúc khởi động; sau khi đổi `lab.json` cần khởi động lại trong giai đoạn chuẩn bị.

Kết quả: đội website khớp đội engine; yêu cầu chấm được chuyển tới đúng môi trường. Phân loại: T đối với chuẩn bị profile, đồng bộ token và nhánh RPC collector; C đối với mã bài/ánh xạ; M đối với dữ liệu phiên làm việc cũ. Nhánh legacy `mekodata_bridge` trong collector còn lệnh health ServiceDesk cố định, không được coi là cơ chế tổng quát cho mọi lab.

**Bước 11. Kiểm thử tích hợp và nghiệm thu bài thi**

Thực hiện một lượt thi thử, kiểm tra từng cặp đội–task và toàn bộ đường đi của yêu cầu:

| Nhóm kiểm tra | Điều kiện đạt |
|---|---|
| Truy cập | Mỗi đội vào đúng VM, quyền và phương thức truy cập đúng thiết kế |
| Ứng dụng | Dịch vụ đúng phiên bản, dữ liệu riêng, khởi động/restart hợp lệ |
| Giao vận | ForcAD → wrapper → RPC → collector → SSH → agent hoạt động |
| Checker | `check` xác minh dịch vụ, `put` đặt flag, `get` xác minh flag còn hợp lệ |
| Nộp flag | Nhận diện đúng đội; xử lý flag hợp lệ/sai/trùng/hết hạn theo luật |
| Điểm và website | Điểm, trạng thái và kết quả hiển thị khớp engine |
| Thời gian | Lịch/tick/timeout đủ cho số đội và task thực tế |
| Phục hồi | Biết cách đưa ứng dụng và engine về trạng thái đầu mà vẫn lưu hồ sơ |

Nếu thất bại, xác định lỗi thuộc ứng dụng/checker, cấu hình hay hạ tầng; sửa ở bước tương ứng và thử lại. SSH thông hoặc trang web mở được chưa đủ chứng minh bài chấm đúng. Kết quả test local không thay cho nghiệm thu trên pool thực.

Có thể kiểm tra kết nối website–engine–checker trước khi hoàn thiện Training. Tuy nhiên, sau khi cấu hình Training và cấp quyền, cần thêm một lượt kiểm tra từ tài khoản thí sinh: vào training, nhận đúng quyền VM, đăng nhập website và nộp flag. Kiểm tra bằng tài khoản quản trị không thay thế lượt kiểm tra quyền thí sinh này.

Kết quả: biên bản nghiệm thu gắn với phiên bản source, cấu hình, môi trường và danh sách đội. Phân loại: T đối với khung kiểm thử và bài kiểm tra giao vận chung; C đối với tham số; M đối với test nghiệp vụ riêng và kết quả nghiệm thu của đề/lượt khác.

**Bước 12. Mở thi chính thức và quản lý vòng đời sau thi**

Sau thi thử, lưu hồ sơ, chuẩn bị dữ liệu sạch và kiểm tra lại trước khi cấp quyền cho thí sinh. Source/bản vá, database ứng dụng và trạng thái ForcAD là các phần cần xử lý riêng. Nút reset tick/điểm hoặc bắt đầu lại không tự phục hồi toàn bộ VM.

Cấp quyền truy cập đúng từng đội, chuẩn bị đúng profile, giữ website/container/collector và sandbox hoạt động, rồi bắt đầu trên dashboard. Nếu phân phối bài qua CyberRangeCZ Training, cần chuẩn bị Training Definition, Instance, pool và quyền Training Run theo mô hình tổ chức; không tự đồng nhất một Training Run với một đội A/D khi nhiều đội chung sandbox.

Trình tự Training là tạo/chọn Training Definition chứa hướng dẫn, tạo Training Instance, đặt khoảng thời gian truy cập, gán pool đủ sandbox và cung cấp token vào training cho tài khoản trainee được phân quyền. Token này dùng để vào training sau bước xác thực Portal; không thay tài khoản Portal hoặc token đội website/ForcAD. Tham khảo [Training Instance](https://docs.platform.cyberrange.cz/user-guide-basic/training-agenda/training-instance/).

Trong mô hình cloud tiêu chuẩn, Training Run của một trainee nhận sandbox từ pool. Điều này không phải quy tắc “VM chỉ được có một tài khoản” hoặc yêu cầu mọi đội dùng chung tài khoản trainee. Với topology hiện chứa nhiều VM đội trong một sandbox, tạo run riêng cho mỗi đội sẽ cấp các sandbox riêng, có thể nhân bản cả topology nhiều đội. Nếu cố ý dùng một tài khoản Portal chung cho một sân đấu chung, đó là phương án vận hành riêng, không cung cấp sẵn ranh giới quyền theo đội. Phải xác minh tài khoản VM/GUI và đường truy cập để đội chỉ được quản trị máy được giao; không phát management key hoặc coi việc rút bớt host trong SSH config là cơ chế phân quyền. Quan hệ run–sandbox được mô tả tại [Training overview](https://docs.platform.cyberrange.cz/user-guide-advanced/trainings/trainings-overview/).

Khoảng truy cập Training nên bao phủ thời gian chuẩn bị và thi; giờ hiển thị trên website và lịch tick ForcAD phải được BTC phối hợp riêng. Mã nguồn hiện chưa thể hiện cơ chế tự đồng bộ ba lịch. BTC có thể mở quyền truy cập trước, còn thời điểm sinh/đặt flag và chấm chính thức do lệnh bắt đầu round của ForcAD quyết định. Nếu yêu cầu giữ kín đề tới giờ thi, phải kiểm tra thêm thời điểm cấp quyền VM thực tế.

Khi kết thúc, dừng nhận bài theo cơ chế engine, lưu kết quả/log/cấu hình phiên bản và xuất hồ sơ trước khi thu hồi hoặc tái tạo tài nguyên. Script deploy/recycle của Round 1 là công cụ đặc thù; không dùng nguyên trạng để phục hồi ứng dụng khác.

Kết quả: lượt thi chính thức có hồ sơ và khả năng truy vết. Phân loại: T đối với điều khiển/lưu hồ sơ trong phạm vi hiện có; C đối với cách cấp truy cập và thủ tục phục hồi; M đối với trạng thái điểm/flag/bản vá của lượt cũ và công cụ phục hồi nghiệp vụ khác.

**5. Quy trình bật lại hệ thống sau khi đã cài**

Việc bật lại bài cũ không lặp các bước tạo nội dung, đăng ký định nghĩa hoặc tạo pool. Trình tự là: xác nhận sandbox và cấu hình → bật Docker → chạy website → chạy collector đúng lab → kiểm tra đội/token và trạng thái cuộc thi → tiếp tục hoặc mở lượt theo quyết định tổ chức.

| Việc cần bật | Nơi chạy | Lệnh/thao tác |
|---|---|---|
| ForcAD | Thư mục ForcAD | `docker compose up -d` |
| Website | Thư mục website, terminal riêng | `npm start` |
| Collector | Gốc workspace, terminal riêng | Đặt `MEKO_LAB`, chạy `collect_checker.py` |
| Sandbox | Portal CyberRangeCZ | Xác nhận môi trường/dịch vụ đã hoạt động |
| Cuộc thi | Dashboard ForcAD | Kiểm tra trạng thái rồi tiếp tục/chuẩn bị/bắt đầu phù hợp |

Container bật lại có thể giữ trạng thái một lượt chạy dở; không mặc định đó là lượt thi mới. Dừng bình thường: dừng round trên dashboard, chờ tác vụ hoàn tất, `Ctrl+C` website/collector rồi `docker compose stop`. Không dùng xóa database, volume hay recycle làm cách khởi động thông thường.

`KHOI-DONG-LAI-MEKO.bat` hiện hỗ trợ ForcAD/schema/collector/dashboard cho Meko Boutique. Nó không thay bước cài website hoặc cấp phát sandbox. `localhost` chỉ là máy đang mở trình duyệt; thí sinh trong LAN dùng địa chỉ máy vận hành và đường tới VM được cấp. ForcAD hiện chỉ publish cổng 18080 trên loopback.

**6. Hiện trạng các bài trong repository và mức tích hợp**

| Bài/thành phần | Kết quả đối chiếu source | Hệ quả khi triển khai |
|---|---|---|
| `round1` | Có lab config, adapter, profile, dịch vụ/deploy/recycle riêng | Có thể theo luồng hiện có nếu đủ đội và môi trường; tên VM khác tên đội được khai trong ánh xạ |
| `meko_boutique` | Có lab config, adapter, profile, VM checker và provisioning agent | Có thể theo luồng tích hợp hiện có sau khi xác nhận pool/SSH |
| `fashion_shop` | Có sandbox, ứng dụng và checker CLI; chưa có lab config/adapter/profile riêng trong engine | Chưa thể chỉ đặt `MEKO_LAB` rồi coi đã nối ForcAD; phải bổ sung lớp tích hợp phù hợp |
| `fashion_shop_v2` | Có sandbox/app/CLI checker và desktop/VNC; chưa có lab config/adapter/profile riêng trong engine | Cần nghiệm thu GUI và tích hợp chấm riêng; không dùng thay Meko Boutique theo tên thư mục |
| `shared/service-checker` | Kiểm tra ServiceDesk độc lập | Không phải một engine chấm flag dùng chung cho mọi đề |
| `tools/`, `models/`, `assets/`, `artifacts/` | Công cụ tài liệu/mô hình, tài nguyên và bản xuất | Không phải các service cần bật để cuộc thi hoạt động |

Không coi bản artifact hoặc bản lab có tên tương tự là cùng phiên bản. Cần ghi rõ source/revision thực sự được triển khai.

**7. Ma trận tổng hợp tái sử dụng**

| Thành phần | Tái sử dụng | Phải cấu hình/chỉnh sửa | Phải tạo/cung cấp riêng |
|---|---|---|---|
| Website | Code quản lý đội, giao diện và cơ chế nộp flag | `.env`, lịch và thông tin giải | Hồ sơ đội/nội dung giải mới |
| ForcAD | Engine, scheduler, API, storage engine | Cấu hình nền tảng, profile và lựa chọn bài | Trạng thái lượt thi mới |
| Cấu trúc lab | Mẫu thư mục/schema | Mã bài, task, đội, IP, host | Gói nội dung đúng bài |
| Sandbox | Cơ chế định nghĩa và cấp phát | Topology, image, flavor, mạng | Môi trường riêng khi cần cách ly |
| Provisioning | Khung cài package/source/service | Runtime, đường dẫn, quyền, tài khoản và máy đích | Thao tác cài/phục hồi đặc thù ứng dụng |
| Checker | Khung giao thức/giao vận nếu tương thích | Wrapper, timeout, lệnh gọi, target | Logic nghiệp vụ `check/put/get` của đề khác |
| Collector | Nhánh RPC dùng lab config | `MEKO_LAB`, SSH, agent command | Cầu nối mới nếu giao thức/kiến trúc khác |
| SSH và credential | Cơ chế xác thực/kết nối | Đường dẫn và quyền truy cập | Bộ được cấp cho môi trường/đội mới |
| Kiểm thử | Khung nghiệm thu, test giao vận chung | Tham số theo quy mô | Test nghiệp vụ và biên bản nghiệm thu mới |
| Tái tổ chức thi | Cơ chế điều khiển và lưu hồ sơ | Thủ tục reset theo bài | Dữ liệu đầu sạch; không lấy trạng thái cũ làm mặc định |

**8. Giới hạn cần nêu trong báo cáo**

Mức tái sử dụng hiện nằm ở nền tảng, cơ chế giao vận và trình tự triển khai. Hệ thống chưa tự động hóa hoàn toàn việc tạo một bài mới: export chưa lọc đội theo đợt; `lab.json`, topology, biến provisioning và profile còn khai báo trùng; dashboard thêm bài vẫn cần chỉnh JavaScript; nhiều playbook có tên đội/path cố định; phục hồi ứng dụng còn phụ thuộc từng bài.

Vòng đời chấm hiện có cũng áp dụng các giả định cụ thể. Ví dụ, bước chuẩn bị đang đặt `flag_lifetime=2`, tạo task với timeout 45 giây và các tham số đặt/đọc mặc định. Thay luật thi hoặc loại dịch vụ vượt khỏi giao thức hiện có có thể cần sửa mã engine và kiểm thử lại, không chỉ thêm profile.

Do đó có thể trình bày trong báo cáo: “Hệ thống áp dụng quy trình triển khai có khả năng tái sử dụng thông qua nền tảng quản lý chung, mẫu cấu hình và giao thức tích hợp checker. Khi triển khai bài thi mới, người vận hành giữ lại các cơ chế chung, cấu hình lại môi trường và thông tin cuộc thi, đồng thời tiếp nhận nội dung ứng dụng, kịch bản và logic kiểm tra riêng của bài. Khả năng tái sử dụng không đồng nghĩa với việc tự động sinh đề hoặc triển khai hoàn toàn không cần chỉnh mã nguồn.”

**9. Căn cứ đối chiếu và hướng dẫn thao tác bổ sung**

| Nội dung | Mã nguồn/tài liệu tham chiếu |
|---|---|
| Điểm vào và database website | [app.js](../platform/MekoDataCTF_Website/app.js), [database.js](../platform/MekoDataCTF_Website/config/database.js) |
| Xuất danh sách đội | [export-lab-teams.js](../platform/MekoDataCTF_Website/scripts/export-lab-teams.js) |
| Đồng bộ token | [forcadSync.js](../platform/MekoDataCTF_Website/services/forcadSync.js) |
| Build/chạy engine | [docker-compose.yml](../platform/ForcAD-demo/docker-compose.yml), [CLI setup](../platform/ForcAD-demo/cli/base/setup.py), [Dockerfile nginx](../platform/ForcAD-demo/docker_config/nginx/Dockerfile) |
| Cấu hình bài và vòng đời | [lab_profile.py](../platform/ForcAD-demo/backend/lib/storage/lab_profile.py), [competition.py](../platform/ForcAD-demo/backend/lib/storage/competition.py) |
| Lựa chọn bài trên dashboard | [round-control.js](../platform/ForcAD-demo/front/public/round-control.js) |
| Kết nối engine với sandbox | [collect_checker.py](../platform/ForcAD-demo/collect_checker.py), [labconfig.py](../shared/labconfig.py) |
| Ví dụ provisioning tích hợp | [Meko Boutique playbook](../labs/meko_boutique/sandbox/provisioning/playbook.yml), [trainee-access.yml](../labs/meko_boutique/sandbox/provisioning/trainee-access.yml) |
| Biến thể chưa tích hợp cùng profile | [Fashion Shop](../labs/fashion_shop/README.md), [Fashion Shop V2](../labs/fashion_shop_v2/README.md) |
| Hướng dẫn thực hành cho người mới | [Cài đặt, khởi động và tạo bài theo từng thao tác](QUY-TRINH-TAO-DE-THI-TAI-SU-DUNG.md) |

Các tham chiếu mô tả cấu hình nguồn, không thay thế việc kiểm tra thực tế trên đúng máy vận hành và pool được sử dụng.
