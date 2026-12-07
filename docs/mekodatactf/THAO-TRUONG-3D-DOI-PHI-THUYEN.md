# Thao trường 3D, đội và phi thuyền

Tài liệu này ghi lại phần quản lý đội và hình ảnh thao trường World Arena đã thực hiện đến ngày 03/12/2026.

## Kết quả hiện tại

- Pool có 10 slot `team1` đến `team10`, mặc định 4 đội hoạt động, tối thiểu 2 và tối đa 10. Mỗi đội hoạt động được gán một phi thuyền trên thao trường.
- Trang `/admin/teams` có nút thêm đội và nút gỡ từng đội. Các thao tác thay đổi trạng thái `active` của slot ForcAD, sau đó yêu cầu đồng bộ token. ForcAD chỉ cho đổi roster khi cuộc thi không chạy và vòng ở trạng thái cho phép.
- Trang `/scoreboard` lấy roster từ dữ liệu công khai của ForcAD. Khi roster thay đổi, số phi thuyền, kích thước tàu và khoảng nhìn của camera được cập nhật. Trình dựng WebGL giới hạn 10 tàu.
- Cả 10 mẫu tàu đang hiển thị bằng mesh 3D. Bảy mẫu bổ sung được dựng hình học theo ảnh trong `3D_customize`; ảnh góc nhìn 360° không còn được dùng làm sprite tàu trong cảnh chiến đấu.
- Tàu Team 10 dùng thân trắng bạc và viền sáng trắng để phân biệt rõ với tàu Team 02 có cùng dáng đĩa bay cơ bản.
- Mỗi tàu tự chọn các điểm đến ngẫu nhiên khắp thao trường, qua trái/phải, lên/xuống và thay đổi độ sâu; các tàu không cùng xoay trên một vòng tròn. Mũi tàu bám theo hướng bay; khi giao chiến, nó chuyển hướng về mục tiêu. Có nghiêng thân và cuộn vòng định kỳ.
- Boss UFO tự thu nhỏ dần theo số đội, nhỏ hơn khoảng 20% ở mốc 10 đội so với mốc 4 đội. Boss vẫn tuần tra và tránh vật cản theo đường riêng.
- Mỗi loạt bắn có 12 viên cách nhau 55 ms; 3 viên mang hình ngôi sao 4K, các viên còn lại là tia mảnh. Thời gian bay khoảng 0,14–0,27 giây. Màu và kiểu tia gắn với tàu, đôi lúc thay đổi ngẫu nhiên. Va chạm có chớp sáng, hạt nhỏ, phản lực và khói nhẹ. Âm thanh phát thành các nhịp ngắn theo từng viên.
- Nhãn đội và thanh máu trên đầu tàu co theo kích thước khung hình và số đội để giảm che khuất ở màn hình nhỏ; nhãn boss co theo cùng nguyên tắc.

## Luồng dữ liệu đội

1. `lab_profile.py` định nghĩa 10 địa chỉ/slot của pool và 4 đội hoạt động ban đầu.
2. Giao diện quản trị gọi `adminController.js` → `forcadSync.js` → API `/pool-roster/` của ForcAD để bật hoặc tắt slot. API chặn thao tác ngoài giới hạn 2–10 đội hoặc khi cuộc thi đang chạy.
3. `arenaService.js` đọc trạng thái ForcAD, cung cấp `/scoreboard/state` và luồng SSE `/scoreboard/stream`.
4. Trình duyệt nhận `crypto-range:state`; `scene.js` đồng bộ một tàu cho mỗi đội trong roster và nội suy thay đổi kích thước/camera.

Việc bật/tắt slot ForcAD **không tự cấp hay tắt VM CyberRange**. Hạ tầng 10 slot cần được chuẩn bị trước; VM và mạng cần được vận hành theo quy trình CyberRange riêng. Thao tác roster cũng không tự tạo tài khoản website cho đội.

## Luồng request và hiệu ứng điểm

- **Người chơi:** trình duyệt đến website; nộp flag tại `POST /scoreboard/submit`, website lấy token từ phiên đăng nhập rồi chuyển đến ForcAD `/flags/`. Khi ForcAD ghi nhận capture mới ở `/api/client/arena/`, website đẩy SSE; `scoreboard-ui.js` tạo sự kiện tấn công và `scene.js` cho tàu đội lấy flag bắn tàu nạn nhân. Cổng `20001`–`20040` là đường truy cập dịch vụ VM qua gateway cho người chơi, độc lập với collector.
- **Checker:** ForcAD ticker/Celery gọi checker `check/put/get`; `forcad_rpc.py` ghi RPC nội bộ; `collect_checker.py` xác thực tên task, IP đội và action rồi SSH đến agent trên VM checker. Agent kết nối trực tiếp địa chỉ `10.90.0.11`–`10.90.0.20` của các VM đội, không qua cổng gateway của người chơi. Kết quả SLA hoàn chỉnh của một tick đến SSE; `checker-batches.js` chờ đủ đội đang hoạt động rồi cho UFO boss bắn đồng thời. UP nhận `+1/ticks_per_round` SLA; DOWN nhận 0 của tick, không phải phép trừ điểm trực tiếp.
- Màn hình hẹp dùng bản canvas 2D; bản này cũng nhận cùng batch checker và vẽ UFO cùng tia bắn đến từng đội, thay vì chỉ có hiệu ứng ở WebGL 3D.
- Nút thêm/gỡ đội chỉ ở `/admin/teams`; quản trị viên gán một đội đã đăng ký vào slot ForcAD trước khi thêm. `/scoreboard` chỉ hiển thị số tàu từ roster. Trạng thái đã lưu của một cuộc thi có thể khác mốc mặc định 4 đội; muốn thay đổi sau khi thi cần đi qua quy trình lưu hồ sơ/chuẩn bị vòng mới.

Pool154 đã được kiểm tra bằng request thật ngày 03/12/2026: host key SSH được ghim tại `ops/pool154/known-hosts`; team7 thực dùng `10.90.0.17`; các cổng web gateway của cả 10 đội trả HTTP 200. `khoi-dong/install_checker_agents.py` đọc bí mật Web/Crypto trực tiếp từ từng VM đội rồi cài agent và cấu hình riêng trên VM checker, không ghi bí mật ra workspace. RPC `check` từ collector trả mã 101 cho mẫu Web và Crypto ở cả 10 đội. Bài kiểm thử `arenaEventFlow.test.js` xác nhận capture và tick SLA mới tạo hiệu ứng đúng một lần. Các request kiểm tra này không ghi flag và không làm thay đổi điểm cuộc thi.

## Hệ tọa độ và đường bay

Thế giới 3D dùng `+X` sang phải, `+Y` hướng lên và `+Z` hướng về người xem. Tọa độ trụ dùng cho điểm điều hướng thủ công:

```text
x = r × cos(θ)
y = h
z = r × sin(θ)
```

Vùng nhìn được chia thành 12 ô (4 cột × 3 hàng), gồm cả tâm, bốn phía và các góc. Mỗi tàu tự chọn ô tiếp theo bằng bước nhảy ngẫu nhiên, có độ lệch nhỏ trong ô; điểm đến được ưu tiên cách xa vị trí hiện tại và các điểm đến của tàu khác. Độ sâu cũng được chọn ngẫu nhiên trong khoảng −11 đến −2,5 đơn vị. Tọa độ trên màn hình được chiếu ngược qua camera thành điểm trong thế giới 3D. Nhờ vậy tàu có thể bay qua mọi vùng nhìn thấy, đi gần/xa và không lặp lại một vòng bay cố định.

Bốn điểm liên tiếp tạo một đoạn cong Catmull–Rom. Điểm cuối của đoạn trước trở thành điểm đầu đoạn sau, giữ hướng bay liên tục khi đổi điểm đến. Mỗi đoạn kéo dài khoảng 2,8–7,5 giây tùy khoảng cách. Vị trí, hướng quay và kích thước tiếp tục dùng nội suy theo thời gian (`1 − e^(−λΔt)`) để tránh giật khi thêm/gỡ đội hoặc giao chiến. Bước thời gian di chuyển được xử lý riêng để tàu vẫn dịch chuyển khi thiết bị dựng hình chậm.

Trong console của trang 3D, có thể thử một điểm điều hướng trong 5 giây bằng `window.cryptoArena.setWaypoint('1', 6, Math.PI / 2, 1)`; các tham số lần lượt là ID đội, bán kính, góc radian và độ cao. Sau đó tàu trở lại đường bay ngẫu nhiên.

## Tài nguyên hình ảnh và âm thanh

| Thành phần | Nguồn và cách dùng |
| --- | --- |
| 10 thân tàu | `public/arena-ui/arena3d/ships.js`: mesh 3D, vật liệu kim loại/kính, texture tấm vỏ dùng chung 2K |
| Ảnh tham chiếu bảy mẫu | `3D_customize/*_spaceship/views_360/`: tham chiếu dáng và màu, không dùng trực tiếp để xoay tàu |
| Đạn | Bốn PNG trong `3D_customize/bullet/` được đưa vào `public/arena-ui/assets/bullets/`; bản nguồn 4K dùng cho tia xanh, hồng, vệt lửa và chớp sao |
| Âm thanh | `public/js/scoreboard-sound.js`: phát đoạn ngắn theo sự kiện từng tia, có giới hạn số âm chồng nhau |
| Kết xuất | WebGL/Three.js, giới hạn tối đa 3840×2160 pixel vật lý khi màn hình hỗ trợ; có giảm chất lượng thích ứng nếu GPU chậm |

Các ảnh tham chiếu tàu được tạo từ khung 2D nhỏ, không phải model GLB/PBR. Vì vậy thân tàu hiện là 3D dựng lại theo phong cách game; chưa đạt mức photoreal khi phóng cận cảnh. Texture thân tàu giữ ở 2K để bảo đảm tốc độ, còn nguồn đạn là bản 4K.

## Tệp chính

- `platform/ForcAD-demo/backend/lib/storage/lab_profile.py`: giới hạn và cấu hình pool.
- `platform/ForcAD-demo/backend/services/admin/viewsets/round_control.py`: API roster và điều kiện bật/tắt.
- `platform/MekoDataCTF_Website/controllers/adminController.js`, `services/forcadSync.js`, `views/admin/teams.ejs`: thao tác quản trị.
- `platform/MekoDataCTF_Website/public/arena-ui/arena3d/scene.js`: roster, tọa độ, đường bay ngẫu nhiên, đạn và va chạm.
- `platform/MekoDataCTF_Website/public/arena-ui/arena3d/ships.js`: 10 mẫu thân tàu.
- `platform/MekoDataCTF_Website/public/arena-ui/arena3d/boss.js`: UFO boss, kích thước theo số đội và đường tuần tra.
- `platform/MekoDataCTF_Website/public/js/scoreboard-sound.js`: âm thanh loạt bắn.

## Kiểm tra và ảnh xem trước

Đã mở bản xem trước WebGL với 4 và 10 đội; kiểm tra đường bay riêng của 10 tàu, tia đạn và khói va chạm. Hai lần đo trong trình duyệt với 10 đội cho thấy sau 5 giây cả 10 tàu đều đổi vị trí (khoảng 1,011–3,139 đơn vị thế giới); tỉ lệ boss giảm dần về mức mục tiêu 0,832. `git diff --check` trên các tệp đã sửa không báo lỗi khoảng trắng.

- [Thao trường 4 đội với đường bay ngẫu nhiên](../../artifacts/arena-random-flight-4.png)
- [Thao trường 10 đội với đường bay ngẫu nhiên](../../artifacts/arena-random-flight-10.png)
- [Loạt đạn](../../artifacts/arena-volley.png)
- [Va chạm và khói](../../artifacts/arena-impact-smoke.png)

Ảnh được chụp từ bản xem trước cục bộ, không phải từ cuộc thi ForcAD đang chạy. Chưa kiểm chứng việc bật/tắt VM thật trong CyberRange qua thao tác quản trị này.
