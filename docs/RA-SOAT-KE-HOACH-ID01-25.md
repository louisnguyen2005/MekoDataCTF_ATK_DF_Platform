# Rà soát kế hoạch challenge động ID 01–25

Ngày 08/12/2026. Rà soát trên mã nguồn ở commit 3089a6f và testbed local. “Local” dưới đây chỉ là bằng chứng cho thành phần đã thử; không đồng nghĩa đã nghiệm thu trên CyberRange.

| ID | Kết quả rà soát | Việc còn lại để nghiệm thu thực tế |
|---|---|---|
| 01 | Đã kiểm kê source; bastion 10.32.8.175:22 không kết nối được khi kiểm tra. | Kết nối VPN, đối chiếu service, port, checker, VM và pool thực tế. |
| 02–05 | Có tài liệu thiết kế vòng đời, manifest, hợp đồng checker và namespace trong `THIET-KE-QUAN-LY-CHALLENGE.md`. | Đối chiếu các giả định với runtime và VM thật. |
| 06–07 | Catalog lưu version/hash, archive và restore; có test website local. | Xác nhận dữ liệu và backup catalog thực tế. |
| 08–10 | Admin có danh sách, nhập gói, archive/restore và hiển thị kết quả; thao tác VM qua CLI riêng. | Chưa có nút admin triển khai/rollback trực tiếp; cần kết nối thao tác thực vào giao diện, theo dõi job và xác thực quyền. |
| 11 | Có inventory, host key pinning và SSH preflight. | Kiểm tra fingerprint và SSH trên pool thật. File cấu hình/khóa quản lý là cấu hình môi trường cần cấp riêng. |
| 12–14 | Có agent lưu release, CLI triển khai version và rollback, kiểm thử VM giả lập. | Agent chỉ lưu gói và state, chưa cài/chạy service hoặc đưa route vào runtime. Cần thiết kế và thực hiện adapter runtime theo từng loại service, health check và rollback runtime trước khi coi challenge thực sự được triển khai. Kiểm thử SSH trên VM thật. |
| 15–16 | Checker dynamic có stage/select, version pin và locator theo tick; test check/put/get local. | Kiểm tra registry/checker với service thực tế và các tick trên pool. |
| 17 | Score, SLA, capture và health đã thử bằng PostgreSQL tạm và fixture. | Kiểm thử luồng ticker → checker → submission → scoreboard và dữ liệu thật xuyên nhiều tick. |
| 18 | Có kiểm tra admin, audit và lọc dữ liệu nhạy cảm trong các luồng local. | Rà soát phân quyền đầu cuối cho thao tác triển khai thật và audit theo job. |
| 19 | Có giới hạn tài nguyên checker và kiểm tra gói. | Kiểm thử cô lập trong môi trường triển khai thật, bao gồm network và quyền của runtime adapter. |
| 20 | Có gói Web/Crypto mẫu, test migration và checker HTTP local. | Xác nhận dữ liệu, service và checker tương thích trên VM thật. |
| 21 | Các phần vòng đời được kiểm thử trên website và VM giả lập. | Cần bài test đầu cuối đi từ admin tới runtime service và rollback cùng checker. |
| 22 | Testbed thử hai đội/two ticks, flag hết hạn, scoring/SLA trong PostgreSQL tạm. | Cần kiểm thử bằng ticker và submission qua mạng thực, nhiều tick và nhiều đội. |
| 23 | Có kiểm thử timeout checker, lỗi mạng mô phỏng và batch 10 VM giả lập. | Đo tải, độ trễ và mất SSH thực tế trên pool thử; mô phỏng không chứng minh capacity production. |
| 24 | Có hướng dẫn testbed và hướng dẫn SSH/VM. | Bổ sung quy trình runtime adapter sau khi triển khai và chạy diễn tập thực tế. |
| 25 | Có ba biến thể SQLi trong `labs/challenge_library/web_sql_lab`; README ghi chưa đăng ký ForcAD và chưa có workflow nhập kho. | Hoàn thiện gói và adapter cho một SQLi khác, triển khai vào pool thử, chạy nhiều tick, archive và restore, lưu bằng chứng trước khi đánh Finished. |

## Điểm cần xử lý trước khi gọi là bản hoàn thiện

1. Xây adapter runtime có hợp đồng rõ ràng cho từng service: cài release theo version, kích hoạt đúng route/port, kiểm tra service, gỡ/restore và rollback cả runtime lẫn checker. Không coi việc đổi `current` của agent là service đã chạy.
2. Nối thao tác triển khai, gỡ và rollback từ admin vào job có quyền, ghi kết quả theo VM; kiểm tra đồng bộ catalog, runtime và checker khi một phần thất bại.
3. Kết nối VPN, xác minh pool/bastion và thử lần lượt trên một VM rồi toàn roster. Không dùng dữ liệu thi thật cho diễn tập.
4. Thực hiện ID 25 với challenge SQLi có đường dẫn flag khác, checker đặt/lấy flag qua nhiều tick và kiểm tra archive/restore đầu cuối.

Các ID được ghi Finished trong spreadsheet có phạm vi local như ghi chú của từng dòng; ID 01 và 25 chưa đạt tiêu chí thực địa. Không suy diễn bài test mock thành kiểm thử pool thật. Xem thêm `HUONG-DAN-TESTBED-VA-BAO-CAO-ID21-24.md` và `HUONG-DAN-TRIEN-KHAI-CHALLENGE-VM-ID11-14.md`.
