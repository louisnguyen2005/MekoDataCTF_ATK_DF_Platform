# Testbed và nghiệm thu challenge động — ID 21–24

Cập nhật: 08/12/2026. Testbed dùng Docker, hai service challenge mẫu, VM giả lập trong thư mục tạm và một PostgreSQL mới. Không kết nối hoặc ghi vào pool CyberRange, ForcAD production hay dữ liệu thi thật.

## Dựng và chạy testbed

Yêu cầu Docker đang chạy, Python 3, source challenge hiện có và image phụ thuộc `forcad-demo-admin-api` trên máy. Lượt đầu cần kết nối npm registry để cài dependency khớp `package-lock.json` vào thư mục tạm. Từ thư mục gốc repository:

```sh
python3 ops/challenge_testbed/run.py
```

Script tự build Web/Crypto sample, gắn bốn container (hai loại dịch vụ × hai endpoint đội) vào một Docker bridge riêng, chỉ publish port dịch vụ trên loopback `127.0.0.2` và `127.0.0.3`, chạy checker thật qua health/check/put/get trong hai tick, kiểm tra deployment và website, rồi tạo PostgreSQL riêng cho test ForcAD. Cuối lượt, container, network và image mang mã testbed được xóa kể cả khi bước kiểm thử lỗi. Khóa và flag đều là dữ liệu giả chỉ dùng trong test.

Nếu thiếu image ForcAD local, build từ project trước:

```sh
cd platform/ForcAD-demo
docker compose build admin-api
cd ../..
python3 ops/challenge_testbed/run.py
```

Chạy riêng từng nhóm khi cần khoanh lỗi:

```sh
python3 -m unittest discover -s ops/challenge_checker -p 'test_checker.py' -v
python3 -m unittest discover -s ops/challenge_deploy -p 'test_*.py' -v
```

HTTP integration test và PostgreSQL test được điều phối bởi `ops/challenge_testbed/run.py`, để chắc chắn chỉ chạy với service container và database tạm. Không bật biến môi trường integration để trỏ vào pool thật.

## Kết quả theo ID

| ID | Trạng thái | Kết quả được kiểm tra |
|---|---|---|
| 21 | Finished (local integrated testbed) | Nhập challenge thành draft, tạo và giữ phiên bản bất biến, archive/restore; áp dụng lên VM giả lập, cập nhật version, remove, restore và rollback về bản cũ hoặc trạng thái chưa cài. Kiểm tra hash, đường dẫn gói và lịch sử theo VM. |
| 22 | Finished (local integration) | Web và Crypto chạy trên hai endpoint độc lập; mỗi đội nhận flag riêng ở hai tick. Checker check/put/get hoạt động, get lại flag cũ đúng locator; lớp xử lý submission từ chối flag đã quá tick trước khi gọi ghi điểm. PostgreSQL xác nhận health, UP/DOWN, score, FlagPoints, SLA và battle audit. |
| 23 | Finished (simulated network/load) | CLI triển khai đồng thời tối đa 10 target. Bài test tạo timeout SSH ở `team7`, ghi đủ 10 kết quả riêng, đánh dấu target lỗi và rollback chín VM đã thay đổi. Checker timeout bị dừng cùng process group; deploy khóa công việc trùng và không ghi flag/secret vào audit. |
| 24 | Finished (operations guide) | Hướng dẫn này ghi lệnh dựng testbed, giới hạn môi trường, luồng nhập, stage checker, triển khai, archive/restore/rollback, xử lý lỗi và kiểm thử lại. Quy trình SSH thực tế tham chiếu hướng dẫn ID 11–14. |

## Bằng chứng kiểm thử local

Lượt testbed cuối chạy đạt **34 test**:

- Dynamic checker: 7 unit test; Web/Crypto HTTP integration: 1 test (2 service × 2 đội × 2 tick).
- Quản lý VM: 12 test, gồm batch 10 target chạy song song và lỗi mạng mô phỏng.
- Website admin/import/archive/restore/phiên bản: 7 test Node.
- ForcAD với PostgreSQL tạm: 7 test, gồm wiring, công thức điểm/SLA, flag hết hạn và chấm điểm nhiều tick.

Trong test PostgreSQL, tick 1 ghi nhận một service DOWN, tick 2 kiểm tra phục hồi UP sau khi ticker reset trạng thái. Hai lần capture được tính; scoreboard trả FlagPoints 2460/2340, SLA 0.20/0.19 và tổng 492.0/444.6 cho fixture test. Đây là dữ liệu fixture, không phải điểm của pool 154.

## Luồng admin khi tạo challenge cho lần thi sau

1. Admin mở `/admin/challenges/import`, tải gói `.meko.gz`, chọn version và nhập thành **draft**. Không đưa draft vào trận chỉ bằng thao tác upload.
2. Mở chi tiết challenge, rà manifest, service, port, checker và version; chọn version cụ thể để triển khai.
3. Dừng round/checker theo quy trình tổ chức. Chọn đúng roster VM đang active, sau đó dùng `ops/challenge_deploy/cli.py` với `--transport local` khi test hoặc `--transport ssh` sau khi đã có VPN, host key đã xác minh và agent được cài trên VM.
4. Stage/chọn đúng checker release trong ForcAD theo hướng dẫn ID 15–17. Version và port của checker phải khớp gói/service đang chạy.
5. Chạy health, put/get qua tick mới, chờ checker kết thúc tick và đối chiếu SLA/score/audit trước khi mở round.
6. Khi kết thúc giải, dừng challenge rồi archive trong admin. Archive giữ gói và lịch sử; restore chọn version cụ thể. Nếu rollout lỗi, kiểm tra trạng thái từng VM và dùng rollback trước khi chạy lại.

Chi tiết giao diện catalog/import và trạng thái theo VM nằm ở [hướng dẫn Admin ID 09–10](ADMIN-CHALLENGE-ID-09-10.md), [hướng dẫn triển khai VM ID 11–14](HUONG-DAN-TRIEN-KHAI-CHALLENGE-VM-ID11-14.md), và [báo cáo checker ID 17–20](BAO-CAO-CHALLENGE-ID-17-20.md).

## Lỗi thường gặp

| Dấu hiệu | Kiểm tra / cách xử lý |
|---|---|
| Testbed báo thiếu `forcad-demo-admin-api` | Build image bằng `docker compose build admin-api` trong `platform/ForcAD-demo`, rồi chạy lại. |
| Web/Crypto không healthy hoặc health trả challenge ID khác | Kiểm tra build context `labs/challenge_library/*`, port test, container log và `CHALLENGE_ID`; testbed tự dọn container sau lỗi. |
| Checker trả `110` | Kiểm tra registry/version/digest, key và port đã stage; xem output test ngay trước dòng lỗi. Không dùng secret thật trong testbed. |
| Một target có `failed` hoặc `rollback_failed` | Đối chiếu bảng `catalog_vm_results`/trạng thái của target; không báo cả pool thành công. Với VM thật, kiểm tra SSH, host key, agent và quyền sudo; chỉ chạy lại sau khi các VM cùng về version mong muốn. |
| PostgreSQL test không kết nối | Chạy testbed thay vì gọi test module trực tiếp; script tạo DB/schema mới, đợi `pg_isready`, rồi tự dọn. |

## Giới hạn nghiệm thu

Đã kiểm thử logic SSH timeout bằng transport giả lập, không SSH vào CyberRange. Pool 154, VM thật, tải đồng thời lên hạ tầng thật, checker round đang chạy và hiệu ứng bắn của scoreboard chưa được kiểm chứng trong lượt này. Khi VPN khả dụng, cần smoke test một VM trước, rồi theo roster thật; sau đó xác nhận version/service/checker, tick kế tiếp, điểm và SLA trước khi rollout rộng.
