# Energy-aware edge offloading cho UAV disaster analytics

Bản nháp nội dung thuyết trình gồm 12 slide. Số liệu chính lấy từ thử nghiệm mã hóa 17 tham số trên development validation. Sweep CMA-ES đã hoàn tất 80 lượt bổ sung. Final holdout vẫn khóa.

**Tên dùng trong báo cáo**

- **Ưu tiên deadline** là phương pháp từng gọi là H6. Phương pháp xếp hạng policy theo tỷ lệ vi phạm deadline trước.
- **Tiết kiệm năng lượng có ràng buộc deadline** là phương pháp từng gọi là H7. Trong bảng và tiêu đề ngắn, dùng **Tiết kiệm năng lượng**. Phương pháp tối thiểu hóa năng lượng biên trong nhóm policy đáp ứng ngưỡng DVR.

[Protocol thí nghiệm](../experiments/h7-reduced-full-campaign-v1.json)

## 1. Giới thiệu vấn đề nghiên cứu

### Slide 1 — Xử lý dữ liệu thiên tai tại thiết bị hay trên UAV?

- Thiết bị hiện trường thu thập ảnh để phát hiện đối tượng, phân vùng ảnh và lập bản đồ.
- Thiết bị có giới hạn về pin và năng lực tính toán. UAV mang máy chủ biên có thể tiếp nhận một phần tác vụ.
- Xử lý tại thiết bị tránh chi phí truyền dữ liệu. Gửi lên UAV có thể xử lý nhanh hơn, nhưng phải tính thời gian tải lên, chờ xử lý và trả kết quả.

**Lời dẫn gợi ý.** “Khi một ảnh mới đến, hệ thống phải quyết định xử lý ở đâu. Quyết định này phụ thuộc vào độ gấp của tác vụ, kích thước ảnh, hàng đợi và chất lượng đường truyền tại thời điểm đó.”

### Slide 2 — Câu hỏi nghiên cứu

> Với mỗi tác vụ mới, có thể chọn `LOCAL` hoặc `UAV` để giảm năng lượng xử lý và truyền nhận, đồng thời giữ tỷ lệ vi phạm deadline trung bình không quá 5% hay không?

- Một quyết định tốt phải tính đến cả tác vụ hiện tại và tải đã tích lũy ở hai nơi xử lý.
- Thí nghiệm chính cố định quỹ đạo UAV, tần số CPU và lịch EDF để đo tác động riêng của quyết định offloading.
- **5%** là ngưỡng dịch vụ dùng trong thí nghiệm mô phỏng.

## 2. Các nghiên cứu liên quan

### Slide 3 — Đề tài kế thừa gì từ các nghiên cứu trước?

| Nghiên cứu | Liên hệ với đề tài |
|---|---|
| **Azfar, Huang và Ke (2025)** | Nghiên cứu UAV hỗ trợ điện toán biên khi thiết bị hiện trường gặp gián đoạn điện hoặc kết nối. Đây là nguồn tham chiếu cho bối cảnh ứng phó thiên tai. |
| **Ale và cộng sự (2021)** | Đề xuất học tăng cường sâu cho offloading có xét năng lượng và deadline. Đề tài dùng **E2E-DQN thích nghi**, giới hạn hành động về `LOCAL`/`UAV` để so sánh trong MECSim. |
| **Hansen — CMA-ES** | Cung cấp phương pháp tìm kiếm bộ trọng số liên tục khi chất lượng nghiệm được đo qua mô phỏng. |

Đề tài kiểm tra một policy offloading tuyến tính gọn, với **mục tiêu năng lượng và ngưỡng deadline được phát biểu riêng**. Hai phương pháp **Ưu tiên deadline** và **Tiết kiệm năng lượng** dùng cùng dạng policy để kiểm tra tác động của việc đưa năng lượng vào mục tiêu. [Azfar và cộng sự](https://arxiv.org/abs/2501.15305) · [Ale và cộng sự](https://arxiv.org/abs/2103.07811) · [Hansen](https://arxiv.org/abs/1604.00772)

## 3. Bài toán nghiên cứu

### Slide 4 — Mô hình và quyết định

- **Đầu vào** gồm khối lượng tính toán ước lượng, kích thước ảnh, thời hạn, trạng thái CPU, hàng đợi và đường truyền.
- **`LOCAL`** xếp hàng và xử lý tại thiết bị.
- **`UAV`** tải dữ liệu lên, xếp hàng và xử lý trên UAV, rồi trả kết quả về thiết bị.
- Policy ra quyết định ngay khi tác vụ đến, dựa trên thông tin hiện có.

*Hình gợi ý.* Vẽ một thiết bị ở bên trái và hai nhánh xử lý. Nhánh `UAV` thể hiện cả chiều tải lên và trả kết quả.

### Slide 5 — Hàm mục tiêu tối ưu

$$
\min_{\theta}\quad
J(\theta)=
\frac{\sum_e E_{\text{biên},e}(\theta)}
     {\sum_e N_{\text{phát sinh},e}}
\qquad
\text{với}
\qquad
\overline{\mathrm{DVR}}(\theta)\le 5\%.
$$

- **Năng lượng biên** gồm điện CPU, truyền và nhận dữ liệu của thiết bị lẫn UAV.
- **DVR** là tỷ lệ tác vụ không trả kết quả đúng hạn. Tính DVR riêng cho từng kịch bản rồi lấy trung bình.
- Dùng **tất cả tác vụ phát sinh** làm mẫu số để những tác vụ bị trễ hoặc thất bại vẫn được phản ánh trong đánh giá. Điện động cơ và điện nền được báo trong chỉ số **năng lượng toàn hệ thống**.

**Lời dẫn gợi ý.** “Trong nhóm policy đạt ngưỡng 5%, mình chọn policy dùng ít joule hơn. Nếu hai policy đều vượt ngưỡng, mình ưu tiên policy vi phạm ít hơn.” [Hàm mục tiêu](../experiments/h7-energy-constrained.json)

## 4. Hướng tiếp cận và đề xuất

### Slide 6 — Mã hóa một policy bằng 17 tham số

$$
s_i=w^\top x_i+b.
$$

- **16 trọng số và 1 hệ số chặn** tạo thành một nghiệm ứng viên.
- Nếu $s_i>0$ và UAV còn hoạt động, chọn `UAV`. Các trường hợp còn lại chọn `LOCAL`.
- Mã hóa gọn dùng `MAP` làm lớp tham chiếu, suy ra độ ưu tiên từ loại tác vụ và giữ điều kiện UAV còn hoạt động ở bước kiểm tra hành động.

**Lời dẫn gợi ý.** “Một nghiệm là một quy tắc dùng lại cho mọi tác vụ. Khi ảnh mới đến, trạng thái $x_i$ thay đổi, còn bộ trọng số đã huấn luyện được giữ cố định.” [Mã hóa 17 tham số](v2/CMA_ES_HYPERPARAMETERS.md)

### Slide 7 — CMA-ES tìm trọng số bằng mô phỏng

1. Khởi tạo quanh policy `SHORTEST_FINISH`.
2. Mỗi thế hệ sinh **24 bộ trọng số** và chấm mỗi bộ trên **cùng 16 kịch bản huấn luyện**.
3. Xếp hạng theo ràng buộc DVR và năng lượng. CMA-ES cập nhật tâm, độ rộng và hướng lấy mẫu cho thế hệ sau.
4. Chọn checkpoint trên 20 kịch bản development. Ngân sách mỗi lượt là **57.600 episode**, tương ứng **150 thế hệ** ở cấu hình mốc.

**GA và DE** chạy với cùng dạng policy, mục tiêu và ngân sách để đo ảnh hưởng của lựa chọn optimizer. [Protocol và ngân sách](../experiments/h7-reduced-full-campaign-v1.json)

## 5. Thiết kế thử nghiệm và đánh giá

### Slide 8 — Kịch bản mô phỏng phân tích dữ liệu thiên tai

| Tác vụ | Đặc điểm mô phỏng | Deadline |
|---|---|---:|
| **`DETECT`** | Tác vụ nhẹ và cần phản hồi nhanh | 1–3 s |
| **`SEGMENT`** | Đầu vào lớn, lấy mẫu kích thước ảnh từ RescueNet | 8–20 s |
| **`MAP`** | Khối lượng tính toán lớn nhất trong ba lớp | 30–90 s |

MECSim mô phỏng chi phí truyền, hàng đợi, xử lý và pin từ các tham số workload. Các chỉ số thu được phản ánh **việc phục vụ tác vụ trong mô phỏng**. [Cấu hình ba lớp tác vụ](../experiments/v21-main-model.json) · [Nguồn mẫu kích thước ảnh](history/AZFAR_REPRO_EVIDENCE_20261118.md#rescuenet-workload-benchmark)

### Slide 9 — Chia tập và đối chứng

- **Train** dùng các kịch bản sinh từ seed huấn luyện để optimizer tìm trọng số.
- **Chọn checkpoint** dùng 20 kịch bản nằm trong development validation.
- **Development validation** gồm **5 bố trí thiết bị × 30 luồng tác vụ = 150 kịch bản**, giống nhau cho mọi policy và baseline.
- **Final holdout** gồm 150 kịch bản riêng, dành cho xác nhận sau khi chốt cấu hình.

Đối chứng gồm `SHORTEST_FINISH`, `DEADLINE_ENERGY`, **Ưu tiên deadline** và Ale E2E-DQN thích nghi. Chạy **10 seed** cho mỗi optimizer của phương pháp **Tiết kiệm năng lượng**, **5 seed** cho **Ưu tiên deadline** và **5 seed** cho Ale-DQN. Sweep đánh giá **17 cấu hình CMA-ES × 5 seed** để giải thích lựa chọn `sigma0`, population và số kịch bản mỗi ứng viên. [Protocol đánh giá và sweep](../experiments/h7-reduced-full-campaign-v1.json)

## 6. Kết quả

### Slide 10 — CMA-ES tiết kiệm năng lượng giảm 12,2% năng lượng biên trên validation

| Phương pháp | DVR ↓ | Năng lượng biên / tác vụ phát sinh ↓ |
|---|---:|---:|
| `SHORTEST_FINISH + EDF` | 4,73% | 18,15 J |
| `DEADLINE_ENERGY + EDF` | 6,72% | 19,33 J |
| Ưu tiên deadline + CMA-ES | **0,26%** | 18,02 J |
| Ale E2E-DQN thích nghi | 5,84% | 18,25 J |
| **Tiết kiệm năng lượng + CMA-ES** | 4,86% | **15,93 J** |
| Tiết kiệm năng lượng + GA | 4,80% | 16,37 J |
| Tiết kiệm năng lượng + DE | 4,75% | 16,33 J |

**In đậm trong hai cột chỉ số** là giá trị thấp nhất của từng cột. Cả ba optimizer của phương pháp **Tiết kiệm năng lượng** đạt **DVR ≤ 5% ở 10/10 seed**. Ở từng seed, khoảng tin cậy 95% theo cặp xác nhận giảm năng lượng biên so với `SHORTEST_FINISH` trên development validation. [Bảng kết quả](../target/mec/h7-reduced-full-campaign-v1-dc2/core-methods.csv) · [Khoảng tin cậy](../target/mec/h7-reduced-full-campaign-v1-dc2/paired.csv)

### Slide 11 — Đánh đổi về độ trễ và tác động của mã hóa gọn

- **Độ trễ.** P95 của các tác vụ hoàn thành tăng từ **23,13 s** với `SHORTEST_FINISH` lên **31,72 s** với CMA-ES tiết kiệm năng lượng.
- **Năng lượng toàn hệ thống.** Khoảng **530,28 J/tác vụ đúng hạn** với CMA-ES tiết kiệm năng lượng, so với **530,46 J** ở `SHORTEST_FINISH`. Mức giảm **12,2%** ở slide trước áp dụng cho **năng lượng biên trên mỗi tác vụ phát sinh**.
- **17 so với 20 tham số.** CMA-ES đạt **15,93 so với 15,96 J/tác vụ**. Chênh lệch thay đổi theo seed. Lý do chọn mã hóa 17 tham số là **loại được thông tin dư thừa và giữ hiệu quả validation ở mức tương đương**.

[Năng lượng và độ trễ theo từng seed](../target/mec/h7-reduced-full-campaign-v1-dc2/summary.csv) · [So sánh 17 và 20 tham số](../target/mec/h7-reduced-full-campaign-v1-dc2/reduced-vs-full-same-seed.csv)

**Bảng bổ sung về chọn siêu tham số.** Các cấu hình dưới đây được so trên cùng 5 seed, với ngân sách 57.600 episode mỗi lượt. Kết quả 10 seed của thí nghiệm chính nằm ở slide 10.

| `sigma0` / population / kịch bản mỗi ứng viên | DVR ↓ | Năng lượng biên / tác vụ ↓ | Seed có CI 95% giảm năng lượng so với mốc |
|---|---:|---:|---:|
| **0,2 / 24 / 4 — cấu hình được chọn** | 4,75% | **15,78 J** | **5/5** |
| 0,2 / 24 / 8 | 4,84% | 15,80 J | **5/5** |
| 0,2 / 24 / 16 — cấu hình mốc | 4,85% | 15,97 J | — |
| 0,2 / 24 / 40 — DVR thấp nhất trong sweep | **4,43%** | 16,19 J | 0/5 |

Cấu hình **0,2 / 24 / 4** có năng lượng thấp nhất trong 17 cấu hình, đạt DVR ≤ 5% ở **5/5 seed**. Mức giảm so với mốc là khoảng **1,16%** trên cùng nhóm seed. [Đủ 17 cấu hình](../target/mec/h7-reduced-full-campaign-v1-dc2/sweep-settings-summary.csv) · [Tiêu chí chọn](../experiments/h7-reduced-full-campaign-v1.json)

## 7. Bình luận

### Slide 12 — Ý nghĩa, giới hạn và bước xác nhận

- **Ý nghĩa.** Phương pháp Tiết kiệm năng lượng đánh đổi một phần độ trễ để giảm điện xử lý và truyền nhận trong giới hạn deadline đã đặt. Phương pháp Ưu tiên deadline minh họa lựa chọn phù hợp khi cần giảm tỷ lệ vi phạm.
- **Phạm vi.** Bằng chứng đến từ mô phỏng một UAV làm nút biên với quỹ đạo cố định. Đợt chính đánh giá **6.300 episode**. Trình kiểm chứng ghi **0 lỗi trên 42 trace**.
- **Mở rộng đường bay.** Trong pilot hai cụm đổi tải, vòng 100 m kết hợp policy Tiết kiệm năng lượng đạt **7,21% DVR sau khi chuyển cụm**. CMA-ES học hướng tốt nhất đạt **7,98%** và dùng nhiều điện hơn. Có thể chuyển phần này sang slide dự phòng nếu hội đồng hỏi về quỹ đạo.
- **Bước xác nhận.** Sau khi chọn siêu tham số trên development theo tiêu chí đã đăng ký, đánh giá cấu hình đã chọn trên final holdout trước khi chốt kết luận luận văn.

[Kiểm chứng thí nghiệm chính](../target/mec/h7-reduced-full-campaign-v1-dc2/verification.json) · [Pilot đường bay](../target/smoke/switching-demand-flight-pilot-v1/post-switch.csv)

**Câu kết để nói**

> “Trên tập development validation, policy Tiết kiệm năng lượng với 17 tham số giảm 12,2% năng lượng xử lý và truyền nhận trên mỗi tác vụ phát sinh so với `SHORTEST_FINISH`, đồng thời giữ tỷ lệ vi phạm deadline dưới 5% ở cả 10 seed CMA-ES. Sweep đã xác định cấu hình ưu tiên để kiểm tra trên tập test độc lập.”
