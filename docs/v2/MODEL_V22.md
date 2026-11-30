# Điều khiển hướng bay trong MECSim v2.2

`STEERED` là chế độ bay tùy chọn. UAV bắt đầu ở tâm vùng mô phỏng, hướng đông, giữ độ cao từ cấu hình UAV. Mỗi `decision_interval_s` giây, bắt đầu từ giây 0, policy chọn giữ hướng, rẽ trái hoặc rẽ phải. Góc rẽ mỗi lệnh là `turn_deg`. UAV đi thẳng với `speed_mps` cho đến mốc tiếp theo. Nếu điểm cuối chặng nằm ngoài vùng vuông, UAV treo trong chặng đó và vẫn ghi nhận hướng mới. Năng lượng chặng dùng tốc độ thực tế, kể cả tốc độ 0 khi treo. Mô hình giả định đổi hướng tức thời tại mốc quyết định.

Khi có quyết định bay và tác vụ đến cùng thời điểm, lệnh bay được xử lý trước. Policy bay quan sát vị trí, hướng, tốc độ, phần pin còn lại, hàng đợi CPU UAV, số tác vụ đang hoạt động và tâm vị trí các thiết bị có tác vụ đang hoạt động. Sóng vô tuyến lấy vị trí tại đầu block, kể cả khi block bắt đầu trước lần rẽ gần nhất. UAV ngừng nhận lệnh khi hết pin.

## Dùng từ Python

Khởi tạo `MecEnv(model=..., flight_control=True)` với `model["trajectory"]["type"] = "STEERED"`. Giữ hai hàm quyết định riêng và phân luồng theo `info["decision_kind"]`.

| Loại sự kiện | Action |
|---|---|
| `flight` | 0 giữ hướng, 1 rẽ trái, 2 rẽ phải |
| `offload` | 0 LOCAL, 1 UAV |

Quan sát bay dùng 10 giá trị chuẩn hóa theo thứ tự `FLIGHT_FEATURES`, đệm 0 tới 19 phần tử. Quan sát offloading giữ thứ tự `FEATURES`. Với `flight_control=False`, simulator dùng lệnh giữ hướng ở mỗi mốc của mô hình `STEERED`. Các mô hình `STATIC` và `CIRCLE` dùng hành vi cũ.

## Trace và phạm vi đánh giá

Với `trace=True`, `save_trace` ghi thêm `flight.csv`. Verifier phát lại các lệnh bay từ tâm vùng, kiểm tra từng chặng, tính lại quãng cách vô tuyến và năng lượng động cơ đến khi hết pin hoặc hết horizon.

`experiments/steered-flight-smoke.json` dùng để kiểm tra simulator. Bằng chứng v2.1 và các chiến dịch hiện tại dùng mô hình riêng đã khóa.

## Pilot CMA-ES

`experiments/steered-cmaes-pilot-v1.json` đăng ký ba loại policy. `steered-offload` chỉ học offloading, `flight-linear` chỉ học hướng bay, `joint-linear` học cả hai. Đầu offloading dùng 19 trọng số và một hệ số chặn. Đầu bay cho điểm rẽ trái và rẽ phải bằng hai hàm tuyến tính trên 10 đặc trưng bay. Hành động giữ hướng có điểm 0 và thắng khi ba điểm bằng nhau. Tất cả bắt đầu với lệnh giữ hướng và cùng đầu offloading ban đầu.

Fitness ưu tiên DVR không quá 5% rồi tối thiểu hóa joule toàn hệ thống trên mỗi tác vụ phát sinh, gồm CPU, truyền nhận, điện nền và động cơ. Trong nhóm vượt ngưỡng, mức vi phạm DVR thấp hơn được ưu tiên. Pilot kiểm tra tích hợp và đối chứng ở ngân sách nhỏ. Chiến dịch quy mô lớn cần hiệu chỉnh mô hình v2.2 và đăng ký tiếp trước khi dùng tập giữ kín.

## Workload hai cụm trong v2.3

`cluster_demand` giữ cùng hai cụm thiết bị ở mọi chế độ tải. Hai tâm nằm ở 20% và 80% chiều dài vùng trên một trục do layout seed chọn. `UNIFORM` chia đều xác suất chọn thiết bị giữa hai cụm. `FIXED` cấp phần tải `task_share` cho cùng một cụm trong suốt episode. `SWITCHING` đổi cụm nhận phần tải đó một lần, tại thời điểm trong khoảng 40–60% cửa sổ đến, do task seed chọn.

Các biến ngẫu nhiên của cụm dùng luồng riêng. Thời điểm đến, loại tác vụ, kích thước dữ liệu, deadline và số chu kỳ vẫn lấy từ các luồng cũ. Policy thấy trạng thái hiện tại. Mốc chuyển cụm chỉ có trong đầu ra khi episode kết thúc. Cấu hình thử nghiệm nằm ở [pilot điểm nóng luân phiên](../../experiments/switching-demand-flight-pilot-v1.json).
