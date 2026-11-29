# Đề xuất giới hạn tải website MekoDataCTF trước cuộc thi

Ngày lập: 17/11/2026. Trạng thái: **đã triển khai trong mã nguồn, chờ diễn tập
trên máy BTC và áp dụng vào môi trường thi**.

Phạm vi ban đầu: cuộc thi 2 round, 3 đội, tối đa 4 thành viên/đội.
Các ngưỡng trong tài liệu là cấu hình khởi điểm để kiểm thử, chưa phải năng lực
phục vụ được bảo đảm của máy chủ.

## 1. Mục tiêu

Hạn chế việc một đội hoặc tài khoản gửi quá nhiều yêu cầu làm ảnh hưởng đến các
đội khác. Ưu tiên giữ ổn định đăng nhập, nộp cờ, bảng điểm và thao tác vận hành BTC.
Thí sinh tự chuẩn bị và chạy script nộp flag bằng ngôn ngữ hoặc công cụ tùy chọn.
BTC cung cấp URL và hướng dẫn gọi API nộp flag hiện có bằng phiên đăng nhập của
tài khoản thí sinh đã vào đội.

Hệ thống cần từ chối yêu cầu vượt hạn mức sớm, giải thích rõ thời gian chờ và
giải phóng tài nguyên khi client ngắt kết nối. Không dùng một hạn mức chung cho
tất cả chức năng vì chi phí xử lý của mỗi luồng khác nhau.

Đề xuất bảo vệ website quản lý và các cổng giao tiếp ForcAD liên quan. Những lỗ
hổng cố ý trong dịch vụ bài thi trên VM nằm ngoài phạm vi thay đổi này.

## 2. Cơ sở từ mã nguồn hiện tại

| Thành phần | Hiện trạng đã đọc | Điểm cần cải thiện |
|---|---|---|
| `services/arenaService.js` | Cache trạng thái, gộp yêu cầu đồng thời, SSE giới hạn toàn cục 500 kết nối | Chưa có giới hạn SSE theo tài khoản/đội; cần xử lý client chậm và dọn kết nối nhất quán. |
| `routes/scoreboard.js` | Proxy nộp cờ lấy token từ đội trong phiên đăng nhập; một số endpoint dữ liệu gọi thẳng upstream | Đặt hạn mức đội trước fetch; các đường dữ liệu tương đương cần dùng cache phù hợp. |
| `docker_config/nginx/http.conf.template` của ForcAD | `/flags` giới hạn 2 request/giây theo token, có giới hạn kết nối | Đồng bộ hành vi với website và xác minh thí sinh chỉ nộp qua cổng website. |
| `helpers/multipart.js` | Đọc toàn bộ upload vào RAM, có giới hạn kích thước | Upload đồng thời vẫn có thể dùng nhiều RAM; cần streaming/tệp tạm, hạn mức đồng thời và timeout. |
| `services/writeupService.js` | Mặc định 100 MB/tệp, tối đa 20 tệp/đội | Cần ngân sách dung lượng theo đội và toàn hệ thống. |
| `controllers/authController.js` | Xác thực đăng nhập/đăng ký, chưa thấy throttle ở các luồng đã đọc | Hạn chế dò mật khẩu và tạo tài khoản hàng loạt trước thao tác tốn CPU/ghi DB. |
| `controllers/teamController.js` | Đã giới hạn thử sai mã vào đội theo tài khoản | Giữ cơ chế hiện có, bổ sung hạn mức thao tác chung và kiểm thử tương tác. |
| `middlewares/incidentForm.js` | Parse một số multipart trước CSRF; có kiểm tra quyền trước parse | Admission control và giới hạn upload phải được đặt trước bước đọc body. |

Đây là quan sát từ checkout hiện tại, chưa phải kết quả thử tải hay kiểm chứng
mọi đường truy cập ở môi trường triển khai.

## 3. Nguyên tắc giới hạn

1. **Theo đội đối với tài nguyên dùng chung của đội:** nộp cờ, upload và ngân sách
   thao tác của đội. Đổi tài khoản thành viên không được tạo thêm hạn mức đội.
2. **Theo tài khoản đối với hành vi cá nhân:** đăng nhập, sửa hồ sơ, mở kết nối.
3. **Theo IP như lớp bổ sung:** nhiều đội có thể chung NAT/IP, nên không dùng IP
   làm khóa duy nhất cho hạn mức thi. Chỉ tin địa chỉ proxy được cấu hình rõ ràng.
4. **Có giới hạn toàn hệ thống:** số kết nối, upload đang chạy và request upstream.
   Bộ đếm cần có thời hạn và giới hạn số phần tử để chính cơ chế chống spam không làm đầy RAM.
5. **BTC có ngân sách vận hành riêng:** tránh khóa thao tác điều khiển khi đội spam;
   các chức năng BTC tốn tài nguyên vẫn phải có giới hạn, không miễn trừ vô hạn.
6. **Không ghi bí mật:** log không chứa password, token đội, cookie hay giá trị flag.

## 4. Hạn mức khởi điểm đề xuất

| Chức năng | Khóa giới hạn | Mức đề xuất | Hành vi khi vượt |
|---|---|---|---|
| Đăng nhập sai | Định danh tài khoản đã chuẩn hóa | 10 lần sai/15 phút | Từ chối tạm thời, không tiết lộ tài khoản có tồn tại. Không khóa vĩnh viễn tài khoản. |
| Yêu cầu đăng nhập | IP | 100 request/5 phút | Chặn đợt gửi lớn trước bcrypt/DB; điều chỉnh sau thử mạng dùng chung. |
| Đăng ký | IP | 10 lần/giờ | Trả thời gian chờ; cần nâng ngưỡng hoặc tổ chức đăng ký trước nếu cả lớp chung IP. |
| Nộp flag bằng web hoặc script | ID đội ổn định | 2 request/giây/đội, tối đa 100 flag/request, tối đa 1 request đang xử lý/đội | Dùng chung hạn mức giữa các thành viên, nút nộp trên web và mọi bản chạy script. Trả 429 kèm `Retry-After` khi vượt tốc độ hoặc hết suất của đội. |
| Sửa hồ sơ/tạo/vào/sửa đội | Tài khoản; thêm ngân sách đội khi đã có đội | 20 thao tác/phút | Trả 429; giữ giới hạn thử sai mã vào đội hiện có. |
| SSE scoreboard | Tài khoản | 2 kết nối đồng thời | Từ chối kết nối mới hoặc chuyển polling có backoff. |
| SSE scoreboard | Đội | 8 kết nối đồng thời | Các thành viên chia sẻ trần của đội. |
| SSE scoreboard | Toàn website | 100 kết nối đồng thời | Trả 503/Retry-After; client giảm tần suất thử lại. |
| SSE khách chưa đăng nhập | IP và trần toàn website | Đề xuất 4 kết nối/IP, nằm trong trần 100 | Dùng cache công khai; kiểm thử tác động NAT trước khi chốt. |
| Đọc scoreboard qua polling | Phiên; thêm giới hạn IP rộng cho khách | 1 request/2 giây/phiên | Trả 429, giữ ETag/cache; giới hạn IP ngăn tạo phiên mới để vượt hạn mức. |
| Write-up | Tệp/đội | 25 MB/tệp, đề xuất tổng 200 MB/đội | Tệp quá lớn trả 413; vượt quota báo rõ dung lượng còn lại. |
| Upload write-up/bằng chứng | Đội và toàn website | 1 upload đang chạy/đội, 2 lượt thí sinh toàn website và 1 suất riêng cho BTC | Từ chối trước parse multipart khi hết suất. |
| Báo sự cố mới | Đội | Đề xuất 5 báo cáo/10 phút | Trả 429; cung cấp kênh liên hệ BTC khi sự cố khẩn cấp. |
| Bình luận sự cố | Đội | Đề xuất 20 bình luận/5 phút | Trả 429, không làm mất lịch sử đã gửi. |

Ngưỡng write-up phải được BTC duyệt theo yêu cầu bài nộp. Đính kèm sự cố tiếp tục
giữ giới hạn riêng hiện có, không tự nâng lên 25 MB.

Giới hạn 2 request/giây phải được kiểm tra tương thích với nginx hiện tại, kể cả
cách xử lý burst và nhiều thành viên nộp cùng lúc. Không chỉ đặt hai bộ đếm độc lập
rồi giả định hai lớp có hành vi giống nhau.

## 5. Các thay đổi dự kiến

### 5.1. Dùng API nộp flag hiện có cho script do thí sinh tự viết

BTC công bố URL website, cách đăng nhập, giờ nhận flag và hạn mức đã nghiệm thu
trước khi thi. Nút nộp trên website và script đều dùng endpoint hiện có.

| Thành phần | Cách dùng và thay đổi dự kiến |
|---|---|
| Phương thức và đường dẫn | `POST /scoreboard/submit` trên website Meko |
| Xác thực | Đăng nhập bằng tài khoản đã vào đội và giữ cookie phiên `mekodata.sid`. Gửi `X-CSRF-Token` của chính phiên đó. Script có thể dùng HTTP client có cookie jar. |
| Dữ liệu gửi | `Content-Type: application/json`, ví dụ `{"flags":["FLAG_EXAMPLE"]}`. Mỗi lô có 1–100 chuỗi, tối đa 100 ký tự mỗi chuỗi và tối đa 20 KB cho body. |
| Kết quả | Giữ định dạng phản hồi hiện tại từ ForcAD. BTC ghi rõ các phản hồi thường gặp, gồm lỗi dữ liệu, phiên hết hạn, sai CSRF và ngoài giờ nhận flag. |
| `429` | Bổ sung `Retry-After` cho lô bị từ chối do hạn mức trước bước chấm. Script chờ ít nhất số giây trong header rồi gửi lại nếu còn trong thời gian nhận flag. |
| `503` hoặc timeout | Khi mất phản hồi hoặc chưa rõ kết quả, script tránh gửi lại ngay. Chỉ hướng dẫn gửi lại tự động sau khi BTC xác minh cơ chế chống cộng điểm trùng. |

- Nếu tự đăng nhập qua HTTP, script lấy `_csrf` từ `GET /login`, gửi form
  `POST /login` và giữ cookie mới. Sau đó tải `/scoreboard` để lấy CSRF của phiên
  đã đăng nhập. Dùng lại phiên cho nhiều lần nộp flag.
- Đặt hạn mức theo ID đội xác định từ phiên trước khi gọi ForcAD. Nhiều tài khoản
  hoặc nhiều phiên trong cùng một đội dùng chung hạn mức.
- Giữ ForcAD nội bộ và dùng API trên website làm đường nộp cho script. Áp giới hạn
  body và yêu cầu chưa xác thực sớm. Dành đủ suất xử lý cho 3 đội, đặt trần tổng để
  bảo vệ ForcAD và tránh hàng đợi vô hạn. Đo cả số flag mỗi giây với các lô lớn
  nhất hợp lệ trước khi chốt ngưỡng hoặc đặt thêm trần theo số flag.
- Không ghi cookie, CSRF hoặc nội dung flag vào log của API. BTC công bố hướng dẫn
  để các đội tự kiểm tra script trước giờ thi.

### 5.2. Middleware hạn mức và thứ tự xử lý

- Tạo lớp giới hạn dùng chung với cấu hình theo từng nhóm route.
- Đặt giới hạn IP sớm trước parser/body và thao tác tốn tài nguyên.
- Sau khi xác định phiên/tài khoản/đội, áp hạn mức đội trước xử lý nghiệp vụ.
- Với multipart, xác thực và cấp suất upload trước khi đọc tệp; kiểm CSRF ở vị trí
  phù hợp với dạng request, không để request chưa được kiểm quyền đọc tệp lớn.
- Không tạo tác vụ nền cho từng request bị từ chối.

### 5.3. Upload

- Chuyển từ tích lũy toàn bộ body trong RAM sang streaming có giới hạn ra tệp tạm.
- Kiểm Content-Length khi có; vẫn đếm byte thực nhận khi client không khai báo hoặc khai sai.
- Giới hạn tổng byte, số tệp, header multipart, thời gian đọc và thời gian không có dữ liệu.
- Kiểm quota và cập nhật metadata nhất quán để hai upload đồng thời không vượt quota.
- Giải phóng suất và dọn tệp tạm ở cả thành công, lỗi, timeout, aborted và đóng kết nối.
- Giữ kiểm tra chữ ký tệp, phần mở rộng và phân quyền tải/xóa hiện có.

### 5.4. Scoreboard và SSE

- Giữ cache và cơ chế gộp fetch hiện có; rà soát các endpoint proxy gọi thẳng upstream.
- Áp trần kết nối theo tài khoản/đội/khách/toàn hệ thống.
- Dọn kết nối và bộ đếm đúng một lần trên close/error/timeout.
- Khi `res.write()` báo backpressure, không tiếp tục đẩy vô hạn; giới hạn dữ liệu chờ
  và đóng kết nối quá chậm để client có thể nối lại.
- Khi SSE không khả dụng, polling có backoff/jitter và tần suất tối thiểu phù hợp;
  tránh nhiều tab đồng loạt reconnect.
- Chỉ cache dữ liệu công khai dùng chung; không trộn dữ liệu riêng của các đội.

### 5.5. Giao diện và phản hồi

- 429: vượt hạn mức, có `Retry-After` và thông báo thời gian chờ.
- 413: vượt dung lượng body/tệp.
- 503: hết khả năng phục vụ tạm thời hoặc upstream không sẵn sàng.
- Giữ định dạng JSON cho API và trang lỗi phù hợp cho form HTML.
- Giữ nội dung người dùng trên form để họ chủ động thử lại. Với API nộp flag, áp
  quy tắc gửi lại theo mục 5.1.
- Không trả password, token, cookie hay flag trong log của lớp giới hạn tải.

### 5.6. Cấu hình và giám sát

- Công khai tên biến cấu hình trong `.env.example`, có mặc định và kiểm tra giá trị hợp lệ.
- Ghi số request bị hạn chế theo nhóm chức năng, số upload/SSE đang hoạt động,
  thời gian gọi ForcAD và lỗi upstream.
- Log tổng hợp/có giới hạn tần suất để một đợt spam không làm đầy đĩa.
- Ban đầu giả định một process website. Nếu chạy nhiều process hoặc nhiều máy,
  phải dùng bộ đếm dùng chung hoặc cơ chế tương đương; bộ đếm RAM riêng không bảo đảm hạn mức chung.

## 6. Phạm vi file dự kiến

| Nhóm | File/module cần xem hoặc sửa |
|---|---|
| Tích hợp và cấu hình | `app.js`, `.env.example`, middleware hạn mức mới |
| Đăng nhập/đăng ký | `routes/auth.js`, `controllers/authController.js` |
| Đội và sự cố | `routes/team.js`, `controllers/teamController.js`, `middlewares/incidentForm.js`, controller sự cố |
| Nộp flag/scoreboard | Hạn mức tại `routes/scoreboard.js`, hướng dẫn gọi endpoint hiện có, `services/arenaService.js` và mã client scoreboard |
| Upload | `helpers/multipart.js`, `services/writeupService.js`, các controller gọi parser |
| Kiểm thử/tài liệu | Test hạn mức, upload, SSE; bổ sung hướng dẫn kiểm thử trước thi |

Rà soát cấu hình nginx của ForcAD để hai lớp giới hạn tương thích và xác minh
cổng ForcAD chỉ truy cập được từ hạ tầng nội bộ.

## 7. Thứ tự triển khai

1. **Baseline và test tái hiện:** ghi trạng thái hiện tại; viết test cho yêu cầu vượt
   hạn mức và tính độc lập giữa các đội. Xác nhận test thất bại đúng nguyên nhân.
2. **Nộp cờ và xác thực:** bảo vệ tài nguyên CPU/DB/upstream, trả 429 rõ ràng;
   kiểm người dùng chung IP và nhiều thành viên cùng đội.
3. **Upload:** admission control, streaming/tệp tạm, quota, timeout và cleanup.
4. **Scoreboard/SSE:** trần kết nối, cache proxy, backpressure và backoff client.
5. **Giám sát và thử tải:** đo baseline, tăng tải theo bước, điều chỉnh ngưỡng.
6. **Triển khai bản đã nghiệm thu:** lưu cấu hình cũ, có phương án hoàn tác, kiểm tra
   lại bằng tài khoản đủ 3 đội trước khi mở thi.

Ưu tiên triển khai trong bản riêng; không chạy thử tải hoặc restart website phục vụ
cuộc thi khi chưa có lịch bảo trì/diễn tập được BTC chấp thuận.

## 8. Kịch bản kiểm thử bắt buộc

| Ca | Kỳ vọng |
|---|---|
| Team1 chạy nhiều script và dùng nút nộp web, team2/team3 gửi bình thường qua API và web | Team1 dùng chung một hạn mức và nhận 429 kèm `Retry-After`; hai đội còn lại tiếp tục nhận kết quả, kể cả khi cả ba đội chung IP. |
| Gửi lô hợp lệ, thiếu phiên, sai CSRF, ngoài giờ và vượt kích thước | Lô hợp lệ nhận phản hồi như nút nộp trên website. Lỗi xác thực và dữ liệu bị từ chối trước bước chấm. |
| Hai thành viên cùng team1 nộp liên tục | Dùng chung hạn mức đội, không được nhân đôi ngân sách. |
| Ba đội chung IP LAN/NAT | Không bị khóa chung chỉ vì một đội vượt hạn mức đội. |
| Request giả X-Forwarded-For | Không đổi được khóa IP khi proxy chưa được tin cậy. |
| Đăng nhập sai nhiều lần | Throttle đúng hạn; thông báo không phân biệt tài khoản tồn tại. |
| Tạo nhiều phiên khách | Không vượt trần tài nguyên thông qua việc tạo session mới. |
| Upload vượt giới hạn, thiếu Content-Length hoặc khai sai | Đếm byte thực, từ chối đúng, không ghi metadata/tệp hoàn chỉnh dở dang. |
| Upload chậm hoặc ngắt giữa chừng | Timeout/cleanup đúng; suất upload được trả lại. |
| Hai upload cùng đội hoặc nhiều đội đồng thời | Giữ đúng trần đội/toàn cục; quota không bị vượt do race. |
| Đóng tab SSE, lỗi socket và reconnect nhiều lần | Bộ đếm trở về đúng; không rò timer/listener. |
| Client SSE nhận rất chậm | Dữ liệu chờ có giới hạn, RAM không tăng vô hạn. |
| ForcAD timeout hoặc mất kết nối | Website phản hồi có thời hạn; không tích request vô hạn. |
| Hết thời gian hạn chế | Người dùng hoạt động lại bình thường, không bị khóa kéo dài do bộ đếm cũ. |
| Các test chức năng sẵn có | Đăng ký, đội, sự cố, write-up và nộp cờ không đổi hành vi hợp lệ. |

Test unit/integration dùng bộ đếm và đồng hồ kiểm soát được. Kiểm thử tích hợp cần
xác nhận middleware thực sự nằm trước parser/upstream. Kiểm thử tải chỉ chạy trên
môi trường riêng, có giới hạn thời gian và điều kiện dừng.

## 9. Đo tải và tiêu chí nghiệm thu

### Workload ban đầu

- 12 tài khoản thành viên, 3 đội; một nhóm người xem scoreboard riêng.
- Đo từng luồng riêng trước khi chạy hỗn hợp: đọc scoreboard, SSE, submit, upload.
- Tăng số người xem/kết nối theo bước tới các ngưỡng đề xuất; không coi số cấu hình
  tối đa là quy mô đã kiểm chứng.
- Thử một đội vượt hạn mức trong khi hai đội còn lại hoạt động bình thường.

### Dữ liệu cần ghi

- CPU, RSS/heap, dung lượng tệp tạm và dung lượng đĩa.
- Độ trễ p50/p95, tỷ lệ 429/413/503 và lỗi 5xx ngoài dự kiến theo nhóm route.
- Số SSE/upload đang hoạt động và số request upstream đồng thời.
- Bộ đếm, listener, tệp tạm sau khi tải đã dừng và client đã đóng.

### Điều kiện đạt

1. Yêu cầu vượt hạn mức không đi tiếp vào xử lý nặng/upstream.
2. Một đội vượt hạn mức không làm đội khác bị giới hạn theo đội hoặc mất khả năng nộp cờ.
3. Không xuất hiện lỗi 500 do cơ chế giới hạn khi người dùng chỉ vượt ngưỡng thông thường.
4. RAM, kết nối, timer và tệp tạm có giới hạn, được giải phóng sau ngắt/timeout.
5. Không tăng capture/điểm trùng do retry; các luồng hợp lệ vẫn qua test chức năng.
6. Có số đo chứng minh mức tải phục vụ được và hướng dẫn thay đổi ngưỡng/hoàn tác.

Ngưỡng latency và ngân sách RAM cụ thể sẽ chốt sau baseline trên máy BTC. Không
cam kết chống mọi DDoS: nếu đường truyền hoặc hệ điều hành bị bão hòa, cần bảo vệ
ở reverse proxy/hạ tầng cùng với các giới hạn trong ứng dụng.

## 10. Phương án hoàn tác

- Lưu phiên bản source và cấu hình trước khi triển khai.
- Các hạn mức có cấu hình riêng; điều chỉnh từng nhóm theo bằng chứng để tránh
  tắt toàn bộ bảo vệ khi chỉ một chức năng đang quá chặt.
- Dừng nhận upload mới, chờ upload đang chạy hoàn tất hoặc timeout trước restart.
- Khi quay lại bản trước, giữ nguyên dữ liệu đội, điểm và tệp đã nộp; không reset DB.
- Kiểm tra lại nộp cờ bằng 3 đội và khả năng vận hành của BTC sau hoàn tác.

### Trình tự áp dụng trên máy BTC

1. Xác nhận bản source và cổng website thực sự phục vụ phòng thi. Xác nhận
   `FORCAD_URL` đi nội bộ và cổng ForcAD gốc không truy cập được từ máy thí sinh.
   Nếu dùng reverse proxy, chỉ cho proxy vào cổng gốc và kiểm tra IP chuyển tiếp,
   timeout, giới hạn kết nối và chế độ SSE tại proxy.
2. Chuẩn bị bản riêng với phiên bản Node phù hợp lockfile, chạy `npm ci` và
   `node --test tests/*.test.js` trong `platform/MekoDataCTF_Website`. Dùng dữ liệu
   giả lập hoặc bản sao dành cho diễn tập. Đối chiếu ngưỡng trong `.env.example`.
3. Diễn tập với cả ba đội. Đo p95 cho đăng nhập và nộp flag, RAM và ổ đĩa, tỷ lệ
   429/413/503, số upload và SSE đang hoạt động. Kiểm tra với cấu hình nginx thực
   tế để hai tầng giới hạn nộp flag tương thích. Ghi biên bản trước khi mở thi.
4. Sao lưu nhất quán SQLite và thư mục write-up, giữ bản chạy và cấu hình cũ,
   rồi áp dụng bản đã nghiệm thu trong khung bảo trì. Kiểm nhanh đăng nhập,
   nộp flag bằng script và web, bảng điểm và thao tác BTC sau khởi động.
5. Khi hệ thống thiếu tài nguyên, `WEBSITE_PAUSE_CONTESTANT_UPLOADS=1` tạm dừng
   nhận tệp từ thí sinh, form báo sự cố vẫn gửi văn bản được.
   `WEBSITE_PAUSE_PUBLIC_SSE=1` chuyển thí sinh sang polling. Hai biến có hiệu lực
   sau khi khởi động lại website. Nếu cần quay lại bản trước, giữ nguyên dữ liệu.

Kiểm thử cục bộ dùng 3 đội, phiên đăng nhập thật và ForcAD giả lập trên loopback.
Các cấu hình khởi điểm là 25 MiB mỗi write-up, 200 MiB mỗi đội và 600 MiB toàn
website. Bằng chứng sự cố vẫn giới hạn 2 MiB mỗi tệp, với quota lưu trữ 100 MiB
mỗi đội và 300 MiB toàn website. Log `[website-traffic]` tổng hợp số lượt bị giới
hạn và tài nguyên sử dụng. Các số đo sức chứa và cấu hình proxy còn phụ thuộc
máy BTC và đường mạng phòng thi.

## 11. Những điểm BTC cần chốt

- Write-up có thể giảm từ mặc định 100 MB xuống 25 MB/tệp và 200 MB/đội hay cần mức khác?
- Có bao nhiêu người xem ngoài 12 thành viên để chọn trần SSE/polling phù hợp?
- Thí sinh đăng ký trước hay đồng loạt tại phòng thi dùng chung một IP?
- BTC công bố URL website, thời gian nhận flag và hạn mức API nào sau diễn tập?
- Website triển khai một process trên máy BTC hay có reverse proxy/nhiều process?

Các điểm này ảnh hưởng cấu hình cuối; phần thiết kế hạn mức và test độc lập giữa
các đội có thể chuẩn bị trước. Chỉ triển khai sau khi kế hoạch được duyệt.
