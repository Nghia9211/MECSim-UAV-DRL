# Siêu tham số CMA-ES cần theo dõi trong H7

Campaign H7 gốc tìm **19 trọng số và một hệ số chặn** cho policy chọn xử lý tại thiết bị (`LOCAL`) hoặc gửi lên UAV (`UAV`). Hai siêu tham số CMA-ES đang điều chỉnh trực tiếp là **`sigma0`** và **`popsize`**. Số kịch bản mỗi ứng viên, ngân sách huấn luyện và tần suất chọn checkpoint thuộc quy trình chạy mô phỏng.

## Mã hóa rút gọn của H7

`--policy linear-reduced` tìm **16 trọng số và một hệ số chặn**, tổng cộng **17 tham số**. Hai cờ `DETECT` và `SEGMENT` xác định loại tác vụ với `MAP` làm mốc. Nhãn ưu tiên suy ra từ loại tác vụ. Code vẫn kiểm tra UAV còn hoạt động trước khi tính điểm, vì vậy cờ pin chỉ nằm trong điều kiện chọn hành động. Nó không chiếm một chiều tìm kiếm.

Với ba mức ưu tiên chuẩn hóa 1, 2/3 và 1/3, khi chuyển một checkpoint cũ, cộng (2w_{p}/3-w_{map}) vào trọng số `DETECT`, cộng (w_{p}/3-w_{map}) vào trọng số `SEGMENT`, và cộng (w_{map}+w_p/3+w_{alive}) vào hệ số chặn. Các trọng số còn lại giữ nguyên. Công thức áp dụng cho cấu hình ba loại của H7 v2.1. Nếu sau này ưu tiên thay đổi trong cùng một loại, cần đánh giá lại phép rút gọn. [Mã chuyển trọng số](../../drl/mec_evo.py) · [Protocol smoke](../../experiments/h7-linear-reduced-smoke-v1.json)

## 1. Tham số của bộ tối ưu

| Tham số | Giá trị campaign H7 | Ý nghĩa và chỉ số nên theo dõi |
|---|---|---|
| **Độ rộng tìm kiếm ban đầu** (`--sigma0`) | **0,2** | Điều khiển mức nhiễu ban đầu quanh bộ trọng số khởi tạo. Nhỏ thì thử các policy gần điểm khởi tạo, lớn thì thử thay đổi mạnh hơn. Theo dõi sigma thực tế theo thế hệ, DVR và năng lượng khi mới bắt đầu và ở cuối lượt. |
| **Kích thước quần thể** (`--popsize`, \(\lambda\)) | **24 ứng viên/thế hệ** | Số bộ trọng số được thử trước mỗi lần cập nhật. Với cùng ngân sách và cùng số kịch bản mỗi ứng viên, quần thể lớn thử nhiều ứng viên trong một thế hệ và có ít lần cập nhật hơn. Theo dõi cả số episode và số thế hệ khi so sánh. |
| **Tâm phân phối khởi tạo** (`theta0`) | **Warm start theo `SHORTEST_FINISH`** | Khởi tạo trọng số thời gian dự kiến của `LOCAL` và `UAV` lần lượt là +1 và −1. Các trọng số còn lại và hệ số chặn bằng 0. Lưu cách khởi tạo để so các lượt trên cùng điểm xuất phát. |
| **Cấu trúc hiệp phương sai** (`CMA_diagonal`) | **Hiệp phương sai đầy đủ cho policy 20 tham số** | CMA-ES học được sự đồng biến giữa các trọng số. Wrapper bật chế độ đường chéo khi vector dài hơn 100 phần tử. Ghi chiều vector, chế độ hiệp phương sai và phiên bản `cma` khi đổi dạng policy hoặc môi trường chạy. |

Hệ số tổng hợp ứng viên, tốc độ học ma trận hiệp phương sai và cơ chế thích nghi bước tìm kiếm dùng mặc định của thư viện `cma` trong campaign này. **`sigma0` là giá trị đặt trước. `sigma` theo từng thế hệ là giá trị CMA-ES tự cập nhật**, dùng để chẩn đoán quá trình tìm kiếm. [Mã khởi tạo CMA-ES](../../drl/mec_evo.py)

## 2. Tham số của quy trình huấn luyện và đánh giá

| Tham số hoặc quy tắc | Giá trị campaign H7 | Vì sao cần ghi |
|---|---|---|
| **Kịch bản mỗi ứng viên** (`--episodes`) | **16** | Mọi ứng viên trong một thế hệ dùng cùng 16 cặp layout/task seed. Tăng số kịch bản để chấm mỗi ứng viên trên nhiều workload hơn sẽ giảm số thế hệ với cùng ngân sách. |
| **Ngân sách huấn luyện** (`--budget`) | **57.600 episode/lượt** | Đếm lượt mô phỏng của các ứng viên trong giai đoạn tìm kiếm. Cần giữ bằng nhau khi so hiệu quả sử dụng ngân sách. |
| **Tần suất kiểm tra checkpoint** (`--val-every`) | **Mỗi 3.840 episode huấn luyện** | Kiểm tra một policy ở tâm hiện tại của CMA-ES mỗi 10 thế hệ trong campaign H7. Lưu cả kết quả lúc khởi tạo và checkpoint được chọn. |
| **Seed huấn luyện** (`--seed`) | **0–9**, gồm 0–4 ban đầu và 5–9 chạy bổ sung | Dùng để kiểm tra độ lặp lại. H7 tách luồng ngẫu nhiên của optimizer và luồng sinh lịch kịch bản theo `split-v1`. Lưu seed và mã băm lịch mô phỏng để tái lập. |
| **Dạng policy** (`--policy`) | **`linear`**, 19 trọng số + 1 hệ số chặn | Xác định số chiều CMA-ES phải tìm. Đổi dạng policy là đổi không gian nghiệm và cần báo cáo riêng. |
| **Hàm mục tiêu và ngưỡng** (`--objective`, `--dvr-cap`) | **`energy-constrained`**, **DVR ≤ 5%** | Ứng viên đạt ngưỡng được xếp theo năng lượng biên trên mỗi tác vụ phát sinh. Ứng viên vượt ngưỡng được xếp theo mức vi phạm trước. Giữ hai giá trị này cố định khi sweep CMA-ES để duy trì cùng bài toán. |
| **Tập chọn checkpoint** | **20 cặp development** | Chọn một checkpoint cho mỗi lượt huấn luyện. |
| **Tập chấm kết quả** | **150 cặp development validation** | Chấm mọi policy và baseline trên cùng bộ kịch bản. Bộ này chứa 20 cặp chọn checkpoint. Final holdout là 150 cặp riêng và nằm ngoài sweep. |
| **Số tiến trình chấm song song** (`--workers`) | Ghi theo lượt, mặc định **6** trong CLI | Dùng để đối chiếu thời gian chạy và tài nguyên máy. Khi báo cáo runtime, ghi thêm host và mức tải nếu có. |

Một thế hệ dùng **24 × 16 = 384 episode**. Với ngân sách 57.600 episode, một lượt CMA-ES có **150 thế hệ**. Episode dùng để chấm checkpoint và đánh giá sau huấn luyện được đếm riêng. [Protocol H7](../../experiments/h7-energy-constrained.json) · [Protocol mở rộng seed](../../experiments/h7-optimizer-seed-extension-v1.json)

## 3. Sweep đã chạy và cách chọn tham số cần xem trước

Sweep development đã chạy **45 lượt** với lưới `sigma0` **0,1 / 0,2 / 0,4**, `popsize` **12 / 24 / 48** và **5 seed (10–14) cho mỗi tổ hợp**. Mỗi lượt dùng 16 kịch bản mỗi ứng viên và ngân sách cố định **11.520 episode**. Với ba kích thước quần thể, số thế hệ tương ứng là **60 / 30 / 15**. Cấu hình **0,2 / 24** được chạy lại trong cùng sweep làm mốc so sánh.

| Ưu tiên theo dõi | Cách dùng |
|---|---|
| **1. `sigma0` × `popsize`** | So trên cùng ngân sách, cùng seed và cùng tập validation. Xem cả tỷ lệ seed đạt ngưỡng DVR và năng lượng trong nhóm đạt ngưỡng. |
| **2. `episodes` × `budget`** | Khi muốn đo độ nhạy với số kịch bản mỗi ứng viên, giữ ngân sách cố định và ghi số thế hệ thực chạy. Khi muốn đo tác động của ngân sách, giữ các tham số còn lại cố định. |
| **3. `val-every` và checkpoint được chọn** | Kiểm tra policy tốt nhất xuất hiện sớm hay muộn. Ghi tần suất kiểm tra để so công bằng giữa các cấu hình. |

Trong sweep ngắn, **`sigma0=0,1`, `popsize=12`** có năng lượng biên trung bình thấp nhất, **16,73 J/tác vụ phát sinh** với **DVR 3,86%**. Mốc **0,2 / 24** đạt **17,01 J/tác vụ** và **3,54% DVR** trong chính sweep đó. Thứ hạng này mô tả ngân sách 11.520 episode. Campaign chính dùng 57.600 episode và một nhóm seed khác. [Cấu hình sweep](../../experiments/h7-cmaes-sweep-dev-v1.json)

## 4. Kiểm tra độ nhạy ở ngân sách đầy đủ

**Trạng thái:** cả hai hàng đợi ngân sách đầy đủ đã dừng theo yêu cầu khi chuyển sang mã hóa 17 tham số. Log và checkpoint từng mốc vẫn còn trên server. Các bảng dưới đây mô tả thiết kế ban đầu cho mã hóa 20 tham số. Kết quả sweep ngắn ở mục 3 đã hoàn tất.

Thiết kế gồm **11 cấu hình × 5 seed (5–9)**. Năm lượt cấu hình mốc đã có. **50 lượt mới** đều dùng **57.600 episode** và được chấm trên cùng 150 cặp development validation.

| Câu hỏi | Cấu hình so sánh | Căn cứ để chọn |
|---|---|---|
| Độ rộng tìm kiếm ban đầu ảnh hưởng thế nào? | `sigma0 = 0,1 / 0,2 / 0,4` ở từng population, giữ 16 kịch bản/ứng viên. | Kiểm tra bước nhỏ có tiết kiệm năng lượng ổn định hơn hay bước lớn tìm được policy tốt hơn sau khi chạy đủ ngân sách. |
| Cần bao nhiêu ứng viên mỗi thế hệ? | `population = 12 / 24 / 48` ở từng `sigma0`, giữ 16 kịch bản/ứng viên. | So 300 / 150 / 75 lần cập nhật với cùng 57.600 episode. |
| Hai tham số có tương tác không? | Đủ **9 tổ hợp** `sigma0 × population`. | Kiểm tra liệu `sigma0` tốt nhất thay đổi theo population. Điều này giúp giải thích lựa chọn cả cặp tham số. |
| Chấm một ứng viên trên bao nhiêu kịch bản? | **8 / 16 / 32** ở `sigma0 = 0,2`, `population = 24`. | So 300 / 150 / 75 thế hệ. Nhiều kịch bản hơn có thể làm thứ hạng ứng viên ổn định hơn, đổi lại ít lần cập nhật hơn. |
| Kết luận ngắn hạn có giữ được khi chạy dài? | Đối chiếu lưới 9 tổ hợp ở **11.520** và **57.600** episode. | Xem thứ hạng có đổi khi tăng ngân sách. Hai giai đoạn dùng nhóm seed khác nhau, nên so thứ hạng một cách mô tả. |

**Quy tắc chọn cấu hình.** Giữ mốc `0,2 / 24 / 16` trừ khi cấu hình khác đạt DVR không quá 5% ở ít nhất **4/5 seed**, có năng lượng trung bình thấp hơn và có **CI bootstrap 95% của chênh lệch năng lượng nằm hoàn toàn dưới 0 ở ít nhất 4/5 seed** khi so với mốc cùng seed. Nếu có nhiều cấu hình đạt, xếp theo năng lượng biên trung bình trên mỗi tác vụ phát sinh. Khoảng tin cậy ghép theo cặp layout–luồng tác vụ trên năm layout development. [Protocol độ nhạy ngân sách đầy đủ](../../experiments/h7-cmaes-full-budget-sensitivity-v1.json)

Các tham số nội bộ của thư viện, điểm khởi tạo, ngưỡng DVR và quy tắc chọn checkpoint được giữ cố định để kết quả quy được về các tham số đang thử. Cấu hình được chọn trên development validation. Final holdout dùng để kiểm tra lại sau khi đã chốt lựa chọn.

### Năm mức giá trị cho mỗi tham số

Mỗi dòng dưới đây thay đúng một tham số so với mốc `0,2 / 24 / 16`, dùng đủ 5 seed cho mỗi mức.

| Tham số | Năm mức | Số thế hệ tương ứng với 57.600 episode |
|---|---|---|
| `sigma0` | 0,05 / 0,1 / 0,2 / 0,4 / 0,8 | 150 ở mọi mức |
| `popsize` | 8 / 12 / 24 / 48 / 60 | 450 / 300 / 150 / 75 / 60 |
| Kịch bản mỗi ứng viên | 4 / 8 / 16 / 32 / 40 | 600 / 300 / 150 / 75 / 60 |

Các mức cực trị mở rộng phạm vi đã thử. Population 60 và 40 kịch bản/ứng viên cho phép chạy trọn thế hệ ngay tại từng mốc 3.840 episode và tại ngân sách 57.600 episode. So sánh năm mức được bổ sung cùng lưới tương tác 3 × 3, tổng cộng **17 cấu hình khác nhau × 5 seed = 85 lượt**. Năm lượt mốc được dùng lại, 50 lượt thuộc đợt đầu và 30 lượt thuộc đợt bổ sung. [Protocol năm mức](../../experiments/h7-cmaes-five-levels-v1.json)

## 5. Checklist ghi kết quả mỗi lượt

- **Cấu hình** — commit nguồn, phiên bản `cma`, dạng policy, cách khởi tạo, `sigma0`, population, số kịch bản mỗi ứng viên, ngân sách và mức DVR cho phép.
- **Khả năng tái lập** — seed huấn luyện, mã băm lịch kịch bản, số thế hệ và episode thực chạy, host và số worker.
- **Diễn tiến** — sigma theo thế hệ, DVR và năng lượng ở các mốc checkpoint, số episode tại checkpoint được chọn.
- **Kết quả validation** — DVR, năng lượng biên trên mỗi tác vụ phát sinh, số seed đạt ngưỡng, khoảng tin cậy theo cặp với `SHORTEST_FINISH`, và P95 độ trễ.

Trong output huấn luyện, `train.json` lưu tham số, lịch sử thế hệ, kết quả chọn checkpoint và tên checkpoint được chọn. `training-schedule.json` lưu lịch kịch bản và mã băm. [Mã ghi log và checkpoint](../../drl/mec_evo.py)
