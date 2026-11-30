# Energy-aware edge offloading cho UAV disaster analytics

Bản nháp nội dung thuyết trình gồm 12 slide. Từ 30/11/2026 mọi chọn lựa (checkpoint, tham số heuristic, cấu hình) được thực hiện trên tập **selection-v1** riêng, còn development validation chỉ dùng để báo cáo. **Đề tài chỉ đánh giá CMA-ES** (cùng E2E-DQN và các baseline). Chỗ nào ghi **(đang chạy)** là chưa có số liệu hợp lệ.

**Câu hỏi và mục tiêu chính (cập nhật 01/12/2026).** Ba lớp tác vụ có mức khẩn khác nhau: `DETECT` (khẩn cấp) > `SEGMENT` (trung bình) > `MAP` (thấp nhất). Đề tài hỏi: *có thể giảm năng lượng biên mỗi tác vụ khi mỗi lớp phải đạt cap DVR riêng (DETECT < 1%, SEGMENT < 5%, MAP < 10%) hay không, và policy tuyến tính 17 tham số học bằng CMA-ES làm được đến đâu so với E2E-DQN có ưu tiên (Ale) và các baseline?* Vượt cap nhỏ được chấp nhận và báo cáo. Kết quả chính là **CMA-ES cap theo lớp (10 seed)**, sau đó **sweep siêu tham số CMA-ES** dưới mục tiêu này (Slide 10d). Đợt đầu với **cap 5% gộp** (một ngưỡng cho DVR trung bình) vẫn giữ làm mốc so sánh vì nó cho thấy vấn đề: độ ưu tiên không nằm trong mục tiêu nên MAP bị hy sinh (Slide 10c). Các lớp, tỷ lệ, deadline, độ ưu tiên và cap đều là **giả định của đề tài** (Slide 8b), chỉ khối lượng SEGMENT là số đo.

**Tên dùng trong báo cáo**

- **Tiết kiệm năng lượng có ràng buộc deadline** là phương pháp từng gọi là H7. Trong bảng và tiêu đề ngắn, dùng **Tiết kiệm năng lượng**. Phương pháp tối thiểu hóa năng lượng biên trong nhóm policy đáp ứng ngưỡng DVR (cap gộp hoặc cap theo lớp).

[Protocol thí nghiệm](../experiments/h7-main-selectv1-v1.json) · [Tập selection](../experiments/selection-v1.json)

## 1. Giới thiệu vấn đề nghiên cứu

### Slide 1 — Bối cảnh bài toán : Xử lý dữ liệu thiên tai tại thiết bị hay trên UAV?

- Thiết bị hiện trường thu thập ảnh để phát hiện đối tượng, phân vùng ảnh và lập bản đồ.
- Thiết bị có giới hạn về pin và năng lực tính toán. UAV mang máy chủ biên có thể tiếp nhận một phần tác vụ.
- Xử lý tại thiết bị tránh chi phí truyền dữ liệu. Gửi lên UAV có thể xử lý nhanh hơn, nhưng phải tính thời gian tải lên, chờ xử lý và trả kết quả.

**Lời dẫn gợi ý.** “Khi một ảnh mới đến, hệ thống phải quyết định xử lý ở đâu. Quyết định này phụ thuộc vào độ gấp của tác vụ, kích thước ảnh, hàng đợi và chất lượng đường truyền tại thời điểm đó.”

### Slide 2 — Câu hỏi nghiên cứu

> Với mỗi tác vụ mới, có thể chọn `LOCAL` hoặc `UAV` để giảm năng lượng xử lý và truyền nhận, trong khi mỗi lớp tác vụ vẫn đạt cap DVR riêng theo mức khẩn (DETECT < 1%, SEGMENT < 5%, MAP < 10%) hay không?

- Ba lớp có mức khẩn khác nhau, nên một ngưỡng DVR trung bình chung không bảo vệ lớp nào có chủ đích. 
- Một quyết định tốt phải tính đến cả tác vụ hiện tại và tải đã tích lũy ở hai nơi xử lý.
- Thí nghiệm chính cố định quỹ đạo UAV, tần số CPU và lịch EDF để đo tác động riêng của quyết định offloading.
- Các cap 1/5/10% là **ngưỡng giả định dùng trong mô phỏng**, không phải SLA thật; độ khả thi của SEGMENT < 5% chưa biết và là một kết quả cần báo cáo.

## 2. Các nghiên cứu liên quan

### Slide 3 — Đề tài kế thừa gì từ các nghiên cứu trước?

| Nghiên cứu                    | Liên hệ với đề tài                                                                                                                                                        |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Azfar, Huang và Ke (2025)** | Nghiên cứu UAV hỗ trợ điện toán biên khi thiết bị hiện trường gặp gián đoạn điện hoặc kết nối. Đây là nguồn tham chiếu cho bối cảnh ứng phó thiên tai.                    |
| **Ale và cộng sự (2021)**     | Đề xuất học tăng cường sâu cho offloading có xét năng lượng và deadline. Đề tài dùng **E2E-DQN thích nghi**, giới hạn hành động về `LOCAL`/`UAV` để so sánh trong MECSim. |
| **Hansen — CMA-ES**           | Cung cấp phương pháp tìm kiếm bộ trọng số liên tục khi chất lượng nghiệm được đo qua mô phỏng.                                                                            |

Đề tài kiểm tra một policy offloading tuyến tính gọn, với **mục tiêu năng lượng và ngưỡng deadline được phát biểu riêng**. Policy này được huấn luyện với mục tiêu có cap DVR theo lớp để kiểm tra tác động của việc đưa độ ưu tiên và năng lượng vào mục tiêu. [Azfar và cộng sự](https://arxiv.org/abs/2501.15305) · [Ale và cộng sự](https://arxiv.org/abs/2103.07811) · [Hansen](https://arxiv.org/abs/1604.00772)

## 3. Bài toán nghiên cứu

### Slide 4 — Mô hình và quyết định

- **Đầu vào** gồm khối lượng tính toán ước lượng, kích thước ảnh, thời hạn, trạng thái CPU, hàng đợi và đường truyền.
- **`LOCAL`** xếp hàng và xử lý tại thiết bị.
- **`UAV`** tải dữ liệu lên, xếp hàng và xử lý trên UAV, rồi trả kết quả về thiết bị.
- Policy ra quyết định ngay khi tác vụ đến, dựa trên thông tin hiện có.

*Hình gợi ý.* Vẽ một thiết bị ở bên trái và hai nhánh xử lý. Nhánh `UAV` thể hiện cả chiều tải lên và trả kết quả.

### Slide 5 — Hàm mục tiêu tối ưu

**Mục tiêu chính: giảm năng lượng biên với ràng buộc DVR riêng từng lớp** (Slide 10d). Với mỗi lớp $c\in\{\text{DETECT},\text{SEGMENT},\text{MAP}\}$:

$$
\min_{\theta}\; J(\theta)\quad\text{với}\quad \mathrm{DVR}_c(\theta)\le \kappa_c,\qquad (\kappa_{\text{DETECT}},\kappa_{\text{SEGMENT}},\kappa_{\text{MAP}})=(1\%,\,5\%,\,10\%).
$$

trong đó

$$
J(\theta)=\frac{\sum_e E_{\text{biên},e}(\theta)}{\sum_e N_{\text{phát sinh},e}},\qquad
\mathrm{DVR}_c(\theta)=1-\frac{\sum_e K_{c,e}(\theta)}{\sum_e N_{c,e}}.
$$

- $\theta\in\mathbb{R}^{17}$: các tham số của policy tuyến tính (Slide 6).
- $J(\theta)$: **năng lượng biên trung bình trên mỗi tác vụ phát sinh** (J/tác vụ), gộp theo tổng trên tổng qua các episode $e$.
- $E_{\text{biên},e}$: điện CPU, truyền (TX) và nhận (RX) tăng thêm do offloading của thiết bị lẫn UAV trong episode $e$. Điện động cơ và điện nền không tính ở đây, chỉ báo trong chỉ số năng lượng toàn hệ thống.
- $N_{\text{phát sinh},e}$: **tất cả** tác vụ phát sinh trong episode $e$. Dùng tổng này làm mẫu số để tác vụ trễ hoặc thất bại vẫn được phản ánh, không giảm được $J$ hay DVR bằng cách bỏ tác vụ khó.
- $N_{c,e}$, $K_{c,e}$: số tác vụ lớp $c$ phát sinh và số tác vụ lớp $c$ trả kết quả đúng hạn trong episode $e$.
- $\mathrm{DVR}_c(\theta)$: tỷ lệ tác vụ lớp $c$ không trả kết quả đúng hạn.
- $\kappa_c$: cap DVR của lớp $c$ (bảng dưới).

Mức vượt cap $\;\xi(\theta)=\sum_c \max\!\big(0,\ \mathrm{DVR}_c(\theta)-\kappa_c\big)$ làm thước đo vô hướng. Khóa so sánh: (a) $\xi>0$ hay không (đạt cả ba cap thì đứng trước); (b) $\xi$ nhỏ hơn đứng trước; (c) $J$ thấp hơn; (d) DVR thấp hơn. **Vượt cap nhỏ không bị loại**, chỉ bị xếp sau policy đạt cap, và được báo cáo thành số điểm phần trăm vượt từng lớp. DVR từng lớp gộp theo tổng số tác vụ của lớp đó trên các episode, không lấy trung bình các tỷ số.

| Lớp       | Mức khẩn                                  | Cap   | Ví dụ trong ứng phó thiên tai                                                                                                 |
| --------- | ----------------------------------------- | -----:| ----------------------------------------------------------------------------------------------------------------------------- |
| `DETECT`  | Khẩn cấp, cần xử lý ngay (deadline 1–3 s) | < 1%  | Phát hiện người còn sống sót trong ảnh nhiệt/RGB để đội cứu hộ chuyển hướng ngay; chậm vài giây là mất cơ hội cứu.            |
| `SEGMENT` | Trung bình (8–20 s)                       | < 5%  | Phân vùng vùng ngập, đường sạt lở để chọn lối vào; trễ vài giây làm đội cứu hộ chọn đường chậm hơn nhưng chưa nguy hiểm ngay. |
| `MAP`     | Thấp nhất (30–90 s)                       | < 10% | Ghép bản đồ thiệt hại tổng thể phục vụ điều phối; có thể cập nhật muộn hơn mà ít ảnh hưởng đến quyết định tại hiện trường.    |

Cap là **giả định** của đề tài gắn với mức khẩn của lớp, không phải tiêu chuẩn nghiệp vụ. Với tỷ lệ tác vụ 40/45/15%, nếu cả ba cap đều chạm thì DVR gộp là 4,15%. Độ khả thi của SEGMENT < 5% chưa biết: trên VAL mọi policy hiện có đều vượt cap này (Slide 10c).

**Lời dẫn gợi ý.** “Mỗi lớp tác vụ có ngưỡng DVR riêng theo mức khẩn. Trong nhóm policy đạt cả ba cap, mình chọn policy dùng ít joule trên mỗi tác vụ hơn; nếu vượt cap thì ưu tiên policy vượt ít hơn.” [Hàm mục tiêu](../experiments/h7-energy-constrained.json)

## 4. Hướng tiếp cận và đề xuất

### Slide 6 — Mã hóa lời giải

$$
s_i=w^\top x_i+b.
$$

- **16 trọng số và 1 hệ số chặn** tạo thành một nghiệm ứng viên.
- Nếu $s_i>0$ và UAV còn hoạt động, chọn `UAV`. Các trường hợp còn lại chọn `LOCAL`.
- Mã hóa lời giải gọn dùng `MAP` làm lớp tham chiếu, suy ra độ ưu tiên từ loại tác vụ và giữ điều kiện UAV còn hoạt động ở bước kiểm tra hành động.

**Bảng 17 tham số.** Mọi đặc trưng đã chuẩn hóa về [0, 1]. Giá trị khởi tạo lấy từ `SHORTEST_FINISH`: UAV nếu thời điểm xong trên UAV sớm hơn trên máy cục bộ.

| #   | Tham số           | Nhóm       | Ý nghĩa                                    | Khởi tạo |
| ---:| ----------------- | ---------- | ------------------------------------------ | --------:|
| 1   | `est_cycles`      | tác vụ     | Số chu kỳ CPU ước lượng                    | 0        |
| 2   | `input_bytes`     | tác vụ     | Kích thước dữ liệu đầu vào                 | 0        |
| 3   | `slack`           | tác vụ     | Thời gian còn lại đến deadline             | 0        |
| 4   | `class0`          | tác vụ     | Cờ lớp `DETECT`                            | 0        |
| 5   | `class1`          | tác vụ     | Cờ lớp `SEGMENT` (`MAP` là lớp tham chiếu) | 0        |
| 6   | `local_backlog_s` | máy cục bộ | Thời gian tồn đọng hàng đợi                | 0        |
| 7   | `local_speed`     | máy cục bộ | Tốc độ xử lý                               | 0        |
| 8   | `local_tasks`     | máy cục bộ | Số tác vụ đang chờ                         | 0        |
| 9   | `uav_backlog_s`   | UAV        | Thời gian tồn đọng hàng đợi                | 0        |
| 10  | `uav_tasks`       | UAV        | Số tác vụ đang chờ                         | 0        |
| 11  | `uplinks`         | kênh       | Số liên kết đang dùng                      | 0        |
| 12  | `distance`        | kênh       | Khoảng cách tới UAV                        | 0        |
| 13  | `local_finish`    | dự báo     | Thời điểm xong nếu xử lý cục bộ            | **+1**   |
| 14  | `uav_finish`      | dự báo     | Thời điểm xong nếu gửi lên UAV             | **−1**   |
| 15  | `local_energy`    | dự báo     | Năng lượng nếu xử lý cục bộ                | 0        |
| 16  | `uav_energy`      | dự báo     | Năng lượng nếu gửi lên UAV                 | 0        |
| 17  | `b`               | hệ số chặn | Thiên lệch chung, đặt điểm cân bằng        | 0        |

Vì sao chọn cách mã hóa lời giải này: (1) đặc trưng đã chuẩn hóa nên trọng số cùng thang đo; (2) 17 tham số đủ nhỏ để CMA-ES hội tụ được trong ngân sách 57.600 episode; (3) khởi tạo đúng bằng `SHORTEST_FINISH` nên tìm kiếm không bắt đầu từ chính sách ngẫu nhiên; (4) nhân trọng số với hằng số dương không đổi hành vi, nên cảnh quan thích nghi có vùng phẳng.

**Lời dẫn gợi ý.** “Một nghiệm là một quy tắc dùng lại cho mọi tác vụ. Khi ảnh mới đến, trạng thái $x_i$ thay đổi, còn bộ trọng số đã huấn luyện được giữ cố định.” [Mã hóa lời giải 17 tham số](v2/CMA_ES_HYPERPARAMETERS.md)

### Slide 7 — CMA-ES tìm trọng số bằng mô phỏng

CMA-ES giữ một phân phối Gauss $\mathcal N(m,\sigma^2 C)$ trên không gian 17 chiều ($m$ là tâm, $\sigma$ là độ rộng bước, $C$ là ma trận hiệp phương sai quyết định hướng). Mỗi thế hệ gồm năm bước:

1. **Lấy mẫu.** Sinh $\lambda=24$ cá thể $\theta_k\sim\mathcal N(m,\sigma^2C)$. Thế hệ đầu: $m$ = `SHORTEST_FINISH`, $\sigma_0=0{,}2$, $C=I$.
2. **Chấm điểm.** Chạy cả 24 cá thể trên **cùng 16 kịch bản** của thế hệ đó (mỗi thế hệ 16 kịch bản mới), thu DVR và joule trên mỗi tác vụ phát sinh $J$.
3. **Xếp hạng, chỉ giữ thứ tự.** Mỗi cá thể có khóa so sánh theo thứ tự ưu tiên (Slide 5): (a) có vượt cap của lớp nào không (không vượt thì đứng trước); (b) mức vượt cap $\xi$ (ít hơn đứng trước); (c) $J$ thấp hơn; (d) DVR thấp hơn. Ví dụ: cá thể A đạt cả ba cap với $J$ = 16 đứng trước cá thể B có $\xi$ = 2 pp và $J$ = 15, vì B vượt cap dù rẻ hơn. Khóa này được đổi thành hạng 0…23, và **CMA-ES chỉ nhìn hạng, không nhìn giá trị tuyệt đối**, nên không cần một hàm thích nghi gộp DVR và joule bằng trọng số. Đợt mốc cap 5% gộp dùng cùng khóa với $\xi$ thay bằng mức vượt trần 5%.
4. **Chọn cá thể để cập nhật.** Chỉ **12 cá thể tốt nhất** ($\mu=\lambda/2$) được dùng, 12 cá thể còn lại không đóng góp vào tâm. Tâm mới là trung bình có trọng số của 12 cá thể đó:

$$
m' = \sum_{i=1}^{12} w_i\,\theta_{i:24},\qquad w_i\propto \ln(12{,}5)-\ln i,\qquad \sum_i w_i=1 .
$$

   Với $\mu=12$ trọng số là 0,245; 0,178; 0,138; 0,110; 0,089; 0,071; 0,056; 0,043; 0,032; 0,022; 0,012; 0,004. Cá thể hạng 1 đóng góp khoảng 25%, hạng 12 chưa đến 0,5%, và 3 cá thể tốt nhất chiếm 56% tâm mới. Số cá thể hiệu dụng $\mu_{eff}\approx 7{,}0$.

   Sau đó $\sigma$ và $C$ cập nhật theo bước đi của tâm (đường tiến hóa) và theo phân bố của 12 cá thể được chọn: nếu tâm liên tục dịch cùng một hướng thì $\sigma$ tăng và $C$ kéo dài theo hướng đó, nếu tâm dao động thì $\sigma$ giảm. Quy tắc này nằm trong thư viện `pycma` 4.6.0, chúng tôi không tự cài.

5. **Checkpoint là tâm $m$**, không phải cá thể tốt nhất của một thế hệ, vì tâm là trung bình của nhiều cá thể nên ít nhiễu hơn. Cứ 10 thế hệ, tâm được chấm trên 20 kịch bản của tập **selection** (không dùng development validation) và checkpoint có khóa tốt nhất được giữ. Ngân sách mỗi lượt là **57.600 episode** (24 cá thể × 16 kịch bản × 150 thế hệ).

**Mã giả.** Khớp với `train()` trong [mec_evo.py](../drl/mec_evo.py); phần cập nhật $m,\sigma,C$ là quy tắc chuẩn của CMA-ES (Hansen, 2016), thực tế do `pycma` 4.6.0 chạy.

```text
Algorithm: CMA-ES huấn luyện policy tuyến tính LOCAL/UAV

Đầu vào:
  θ0 ∈ R^n           tham số khởi đầu (của SHORTEST_FINISH)
  σ0, λ, μ           siêu tham số của CMA-ES (độ rộng bước, số cá thể, số cá thể được chọn)
  E, G               số kịch bản mỗi thế hệ, số thế hệ
  κ_c                cap DVR của từng lớp c ∈ {DETECT, SEGMENT, MAP}
  V, S_sel           chu kỳ chấm checkpoint, tập kịch bản selection
  w_i ∝ ln(μ + 0.5) − ln i,  i = 1…μ,  Σ w_i = 1,  μ_eff = 1 / Σ w_i²

Policy:  π_θ(x) = UAV nếu θ[1..16]·x + θ[17] > 0, ngược lại LOCAL

 1: m ← θ0;  σ ← σ0;  C ← I;  p_σ ← 0;  p_c ← 0
 2: best ← (θ0, key(θ0 trên S_sel))                   # checkpoint số 0
 3: for g = 1 … G do
 4:     B_g ← E kịch bản mới của thế hệ g              # dùng chung cho mọi cá thể
 5:     for k = 1 … λ do
 6:         y_k ~ N(0, C);   θ_k ← m + σ·y_k           # lấy mẫu cá thể
 7:         chạy π_θk trên mọi kịch bản trong B_g
 8:         J_k    ← Σ E_biên / Σ N_phát sinh
 9:         DVR_kc ← 1 − Σ K_c / Σ N_c,   c ∈ {DETECT, SEGMENT, MAP}
10:         ξ_k    ← Σ_c max(0, DVR_kc − κ_c)
11:         key_k  ← ( [ξ_k > 0],  ξ_k,  J_k,  DVR_k )  # so sánh từ điển
12:     end for
13:     sắp xếp theo key tăng dần:  key_(1) ≤ … ≤ key_(λ)   # chỉ dùng thứ hạng
14:     y_w ← Σ_{i=1..μ} w_i · y_(i)                    # bước trung bình của μ cá thể tốt nhất
15:     m   ← m + σ·y_w                                  # tâm mới = Σ w_i θ_(i)
16:     p_σ ← (1 − c_σ)·p_σ + sqrt(c_σ(2 − c_σ)μ_eff) · C^(−1/2) y_w
17:     σ   ← σ · exp( (c_σ / d_σ) · ( ‖p_σ‖ / E‖N(0,I)‖ − 1 ) )
18:     p_c ← (1 − c_c)·p_c + h_σ · sqrt(c_c(2 − c_c)μ_eff) · y_w
19:     C   ← (1 − c_1 − c_μ)·C + c_1·p_c p_cᵀ + c_μ · Σ_i w_i · y_(i) y_(i)ᵀ
20:     if g mod V = 0 or g = G then                     # checkpoint = tâm m
21:         s ← key(m trên S_sel)
22:         if s < best.key then best ← (m, s)
23:     end if
24: end for
25: return best.θ                                        # đóng băng, chạy VAL một lần
```

Các hằng số $c_\sigma, d_\sigma, c_c, c_1, c_\mu$ và chỉ báo $h_\sigma$ lấy giá trị mặc định của `pycma`, phụ thuộc $n$ và $\mu_{eff}$ (không tinh chỉnh). Ý nghĩa của các dòng cập nhật: dòng 16–17 tăng $\sigma$ khi tâm liên tục dịch cùng hướng và giảm khi dao động; dòng 18–19 kéo dài $C$ theo hướng tiến hóa đó và theo phân bố của $\mu$ cá thể tốt nhất.

**Vì sao chọn CMA-ES.** Mục tiêu chỉ cho ra thứ tự giữa các cá thể (khóa so sánh ở bước 3) và mỗi lần chấm điểm là một mô phỏng có nhiễu, nên cần optimizer chỉ dùng hạng và học được hướng, độ rộng tìm kiếm. [Protocol và ngân sách](../experiments/h7-main-selectv1-v1.json)

### Slide 8 — Kịch bản mô phỏng phân tích dữ liệu thiên tai

**Bố trí.** Mỗi kịch bản có **10 thiết bị mặt đất** đặt ngẫu nhiên trong vùng **600 m × 600 m**. Mỗi thiết bị là PI3B, PI4B hoặc Jetson Nano với xác suất bằng nhau. **1 UAV** bay vòng tròn cố định (bán kính 200 m, 10 m/s, độ cao 100 m). Hàng đợi trên UAV xếp theo hạn chót (EDF) và có chiếm quyền (preemptive).

*Hình.* [Sơ đồ kịch bản (PPTX chỉnh sửa được)](figures/scenario-diagram.pptx); bản SVG/PNG cũ còn ở 3 thiết bị.

| Tác vụ        | Đặc điểm mô phỏng                                             | Deadline | Tỷ lệ | Ưu tiên (mức khẩn) |
| ------------- | ------------------------------------------------------------- | --------:| -----:| ------------------ |
| **`DETECT`**  | Tác vụ nhẹ (0,3 MB, 0,3 Gcycle), cần phản hồi nhanh           | 1–3 s    | 40%   | 3 (khẩn cấp)       |
| **`SEGMENT`** | Đầu vào lớn, lấy mẫu kích thước ảnh từ RescueNet (2,1 Gcycle) | 8–20 s   | 45%   | 2 (trung bình)     |
| **`MAP`**     | Khối lượng tính toán lớn nhất (4 MB, 10 Gcycle)               | 30–90 s  | 15%   | 1 (thấp nhất)      |

**Nguồn của ba lớp.** Chỉ `SEGMENT` (kích thước ảnh từ RescueNet, 2,1 Gcycle đo trên DeepLabV3–MobileNetV3) có số đo. `DETECT`, `MAP`, tỷ lệ 40/45/15%, deadline và **độ ưu tiên là giả định**: độ ưu tiên không đến từ bộ dữ liệu ảnh. Vì vậy kết luận về độ ưu tiên là về mô phỏng với giả định này.

MECSim mô phỏng chi phí truyền, hàng đợi và xử lý từ các tham số workload. Mô hình có theo dõi pin nhưng trong các kịch bản này pin không bao giờ cạn, nên **pin không ảnh hưởng đến kết quả**. Các chỉ số thu được phản ánh **việc phục vụ tác vụ trong mô phỏng**. [Cấu hình ba lớp tác vụ](../experiments/v21-main-model.json) · [Nguồn mẫu kích thước ảnh](history/AZFAR_REPRO_EVIDENCE_20261118.md#rescuenet-workload-benchmark)

### Slide 8b — Nguồn của các tham số

Cấu hình: [v21-main-model.json](../experiments/v21-main-model.json) ([MODEL.md](v2/MODEL.md)), EDF có ngắt, không admission control. Chỉ công suất bay UAV ([Zeng và cộng sự, 2019](https://arxiv.org/abs/1804.02238)), pin và công suất thiết bị ([Azfar và cộng sự, 2025](https://arxiv.org/abs/2501.15305)) và khối lượng SEGMENT (đo 0,524 s/ảnh, [TASK_CALIBRATION](history/v1/TASK_CALIBRATION.md)) có nguồn. Phần còn lại là **giả định của đề tài**: kênh, băng thông, tải hệ thống, hình học, khối lượng DETECT/MAP, mọi deadline, tỷ lệ lớp 40/45/15%, độ ưu tiên và cap DVR. Vì vậy kết luận là về **mô phỏng**, không phải dự đoán cho hệ thống thật.

### Slide 9 — Chia tập và đối chứng

- **Train** dùng các kịch bản sinh từ seed huấn luyện (bố trí 1000–1999) để optimizer tìm trọng số.
- **Selection** gồm **5 bố trí × 30 luồng = 150 kịch bản**, đăng ký riêng trước khi chạy. Dùng để chọn checkpoint (20 kịch bản đầu) và để chọn tham số heuristic (150 kịch bản). Không báo cáo kết quả từ tập này.
- **Development validation** gồm **5 bố trí × 30 luồng = 150 kịch bản**, chỉ dùng để báo cáo, giống nhau cho mọi policy và baseline.

*Hình.* [Sơ đồ chia tập (PPTX chỉnh sửa được)](figures/data-split.pptx) · [PNG](figures/data-split.png)

Lý do tách selection: nếu chọn checkpoint hoặc tham số trên một tập rồi báo cáo trên chính tập đó, kết quả bị lạc quan do chọn lọc.

Đối chứng gồm bốn baseline sàn/trần (`ALL_LOCAL`, `ALL_UAV`, `RANDOM`, `THRESHOLD_5`), hai heuristic `SHORTEST_FINISH` và `DEADLINE_ENERGY` (cùng các heuristic đã chỉnh tham số), và Ale E2E-DQN thích nghi. Chạy **10 seed CMA-ES** (cấu hình mốc đăng ký trước, không tinh chỉnh) và **5 seed** cho Ale-DQN **(đang chạy)**. Các baseline không học và không dùng độ ưu tiên nên chạy một lần trên 150 cặp VAL, cùng cấu hình mô hình `v21-main-model.json` (băm sha256 9c1da31e… không đổi từ trước lần chạy). [Protocol](../experiments/h7-main-selectv1-v1.json)

**Cap theo lớp và sweep siêu tham số.** Các baseline không dùng độ ưu tiên và giữ nguyên, nên không chạy lại; các run đợt cap 5% gộp làm mốc so sánh theo lớp. Đợt chính chạy **CMA-ES với mục tiêu cap 1/5/10%, 10 seed (0–9)**, cùng ngân sách 57.600 episode, và **Ale-DQN có ưu tiên** (phần thưởng đúng hạn nhân trọng số tỷ lệ 1/cap, chuẩn hóa để trung bình có trọng số theo tỷ lệ lớp bằng 1; Ale gốc không có trọng số; 1.000.000 bước, 5 seed), chọn checkpoint trên selection-v1, VAL chỉ báo cáo **(đang chạy)**. Sau đó **sweep siêu tham số CMA-ES dưới mục tiêu cap theo lớp** (σ0, λ, số episode mỗi ứng viên; 12 cấu hình × 3 seed, đổi một yếu tố mỗi lần, tham chiếu dùng lại các seed 5–7 của đợt chính; chỉ mang tính khám phá vì n = 3) **(đang chạy)**. [Protocol đợt chính](../experiments/h7-cmaes-classcap-main-selectv1-v1.json) · [Protocol sweep](../experiments/h7-cmaes-classcap-hparam-selectv1-v1.json)

**Heuristic.** Đã chỉnh tham số trên selection (32 chính sách); không cấu hình nào vừa đạt DVR ≤ 5% vừa rẻ hơn `SHORTEST_FINISH + EDF`, nên đây là baseline heuristic mạnh nhất. [Protocol](../experiments/h7-stage1-heuristics-select-v1.json)

### Slide 9b — Các chỉ số đánh giá

Với N tác vụ phát sinh trong episode và K tác vụ trả kết quả đúng hạn (bộ kiểm chứng `verify_mec.py` tính lại từ vết mô phỏng):

| Chỉ số                                                | Công thức                                   | Quy ước                                                                                                                                 |
| ----------------------------------------------------- | ------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| **DVR**                                               | $\mathrm{DVR}=1-K/N$                        | Mẫu số là **mọi** tác vụ phát sinh nên không giảm được DVR bằng cách bỏ tác vụ khó. Trong các kịch bản này vi phạm chỉ là trễ deadline. |
| **DVR theo lớp**                                      | $\mathrm{DVR}_c=1-K_c/N_c$                  | Gộp theo tổng số tác vụ của lớp qua các episode (Slide 10c).                                                                            |
| **Mức vượt cap**                                      | $\xi=\sum_c\max(0,\mathrm{DVR}_c-\kappa_c)$ | Tổng điểm phần trăm vượt cap của ba lớp; $\xi=0$ là đạt cả ba cap (Slide 10d).                                                          |
| **J biên / tác vụ phát sinh** (hàm mục tiêu, Slide 5) | $J=E_{\text{biên}}/N$                       | $E_{\text{biên}}$ = điện CPU + TX + RX tăng thêm do offloading, kể cả tác vụ sau đó trễ hạn. Gộp nhiều episode theo tổng trên tổng.     |

Chỉ số phụ (độ trễ trung bình và P95, J toàn hệ thống trên tác vụ đúng hạn, tuổi thọ pin UAV: censored, chưa so sánh được) có trong [bảng đầy đủ](val-report/summary.md).

**Vì sao ràng buộc DVR mà chỉ so J.** Gộp DVR và năng lượng thành một điểm số buộc phải chọn hệ số tùy ý, nên DVR theo lớp là **ràng buộc** và năng lượng được so trong nhóm policy thỏa ràng buộc: đạt cap luôn xếp trên không đạt; trong nhóm đạt thì J thấp hơn thắng, trong nhóm không đạt thì mức vượt cap $\xi$ thấp hơn thắng. Các cap 1/5/10% là giả định, không phải SLA thật. CMA-ES chạy 10 seed, bảng báo trung bình ± độ lệch chuẩn giữa các seed; so sánh với baseline dùng hiệu ghép cặp trên cùng kịch bản, khoảng tin cậy 95% bằng bootstrap theo cặp và theo bố trí (150 kịch bản chỉ đến từ 5 bố trí).

## 6. Kết quả

### Slide 10 — So sánh các phương pháp trên development validation

| Phương pháp                                               | DVR ↓        | Năng lượng biên / tác vụ phát sinh ↓ |
| --------------------------------------------------------- | ------------:| ------------------------------------:|
| `ALL_LOCAL + EDF` (sàn năng lượng)                        | 29,49%       | 9,55 J                               |
| `ALL_UAV + EDF` (trần năng lượng)                         | 51,79%       | 25,71 J                              |
| `RANDOM + EDF` (50/50)                                    | 10,21%       | 18,97 J                              |
| `THRESHOLD_5 + EDF` (lên UAV khi hàng đợi cục bộ > 5 s)   | 5,84%        | 19,46 J                              |
| `SHORTEST_FINISH + EDF` (heuristic đã chọn)               | 4,73%        | 18,15 J                              |
| `DEADLINE_ENERGY + EDF`                                   | 6,72%        | 19,33 J                              |
| Ale E2E-DQN có ưu tiên (5 seed)                           | (đang chạy)  | (đang chạy)                          |
| CMA-ES, cap 5% gộp (10 seed, mốc so sánh)                 | 4,98% ± 0,17 | 15,89 ± 0,05 J (−2,20 J)             |
| **CMA-ES, cap theo lớp 1/5/10% (10 seed, kết quả chính)** | (đang chạy)  | (đang chạy)                          |

Bốn baseline đầu chạy một lần trên 150 cặp VAL (`h7-baselines-floor-ceiling-dev-v1`, 30/11/2026). `ALL_LOCAL` có J thấp nhất chỉ vì bỏ lỡ 29% deadline, `ALL_UAV` vi phạm hơn một nửa vì hàng đợi UAV, nên hai hàng này là sàn/trần tham khảo, không phải đối thủ. DVR ở bảng này là trung bình DVR từng episode.

Số học máy là trung bình ± độ lệch chuẩn giữa các seed, trên 150 cặp VAL, checkpoint chọn trên selection-v1. Trong ngoặc là chênh lệch J so với `SHORTEST_FINISH + EDF` (âm là tiết kiệm hơn). Khoảng tin cậy 95% của chênh lệch cho CMA-ES: [−2,33; −2,07] theo cặp và [−2,74; −1,42] theo cụm bố trí. CMA-ES tiết kiệm hơn ở **cả 5 bố trí**, nhưng mức tiết kiệm ở bố trí đầu chỉ khoảng 0,7–1,1 J so với 1,8–2,9 J ở bốn bố trí còn lại. Khoảng theo cụm rộng hơn vì 150 cặp chỉ gồm 5 bố trí.

**Lưu ý trần DVR.** Trên VAL, DVR trung bình của CMA-ES nằm sát trần 5% và 5/10 seed vượt trần (DVR cao nhất của một seed: 5,21%). Checkpoint được chọn đúng ≤ 5% trên selection nên đây là khoảng chênh lệch tổng quát hóa selection → VAL, cần nói rõ khi báo cáo. Hàng Ale-DQN và hàng kết quả chính còn chờ lượt huấn luyện kết thúc. [Bảng đầy đủ](val-report/summary.md) [Protocol](../experiments/h7-main-selectv1-v1.json)

### Slide 10c — Vi phạm deadline đến từ lớp tác vụ nào?

DVR tổng ở đây gộp theo số tác vụ nên lệch nhẹ so với bảng Slide 10 (trung bình DVR từng episode), ví dụ CMA-ES 5,06% so với 4,98%. Tỷ lệ lớp trong tải là 40% DETECT, 45% SEGMENT, 15% MAP; DVR từng lớp là trung bình các seed trên 150 cặp VAL.

| Thuật toán                    | DETECT | SEGMENT | MAP    | Vi phạm đến từ (D / S / M) | DVR tổng | J/offered |
| ----------------------------- | ------:| -------:| ------:| -------------------------- | --------:| ---------:|
| `ALL_LOCAL + EDF`             | 9,16%  | 33,10%  | 69,63% | 13 / 51 / 36%              | 28,99%   | 9,55      |
| `ALL_UAV + EDF`               | 22,68% | 91,82%  | 12,54% | 17 / 79 / 4%               | 52,32%   | 25,71     |
| `RANDOM + EDF`                | 2,91%  | 14,52%  | 15,81% | 12 / 65 / 24%              | 10,07%   | 18,97     |
| `THRESHOLD_5 + EDF`           | 2,03%  | 10,32%  | 2,16%  | 14 / 80 / 6%               | 5,79%    | 19,46     |
| `SHORTEST_FINISH + EDF`       | 4,65%  | 5,89%   | 0,25%  | 41 / 58 / 1%               | 4,55%    | 18,15     |
| `DEADLINE_ENERGY + EDF`       | 1,56%  | 13,57%  | 0,29%  | 9 / 90 / 1%                | 6,78%    | 19,33     |
| Tiết kiệm năng lượng + CMA-ES | 0,05%  | 6,15%   | 15,18% | 0 / 55 / 45%               | 5,06%    | 15,89     |

**Điều hình cho thấy**

- **Heuristic vi phạm ở lớp ngắn hạn.** `SHORTEST_FINISH` để vi phạm chủ yếu ở DETECT (deadline 1–3 s) và SEGMENT, hầu như không vi phạm MAP. `DEADLINE_ENERGY` gửi nhiều tác vụ lên UAV (58%) nhưng SEGMENT vi phạm 13,6% (90% tổng vi phạm) và tốn năng lượng nhất; nguyên nhân nhiều khả năng là hàng đợi UAV dồn ở lớp trung bình (giả thuyết, chưa kiểm chứng riêng).
- **Policy học được đổi cơ cấu vi phạm, không chỉ giảm J.** CMA-ES gần như không vi phạm DETECT (0,05%) nhưng vi phạm MAP 15,2%. Tức optimizer dồn "ngân sách vi phạm 5%" vào lớp MAP có deadline dài (30–90 s) và chiếm 15% tải, thay vì lớp DETECT vốn là 40% tải và có deadline chặt. Nguyên nhân cơ chế (MAP nặng và tốn năng lượng để gửi nên dễ bị bỏ qua) là giả thuyết, chưa kiểm chứng.
- **Tiết kiệm của CMA-ES đi kèm hy sinh MAP.** CMA-ES rẻ nhất (15,89 J) nhưng MAP vi phạm 15,2%. MAP có ít tác vụ nên DVR của lớp này dao động mạnh giữa seed.
- **Hàm ý khi báo cáo.** Mục tiêu của đợt cap 5% gộp chỉ ràng buộc DVR **trung bình** 5%, mọi tác vụ có trọng số như nhau, nên không bảo vệ lớp nào có chủ đích. Policy học được tự bảo vệ DETECT (do deadline chặt) nhưng đó là hệ quả, không phải thiết kế. Đặt cạnh cap theo lớp 1/5/10% (bảng dưới), **chưa policy nào đạt cả ba cap**: SEGMENT vượt ở mọi hàng, MAP vượt ở CMA-ES, DETECT vượt ở hầu hết baseline. `SHORTEST_FINISH` vượt ít nhất (4,54 pp) trong các baseline. Chưa có số liệu hàng Ale-DQN trong hình; hàng sẽ thêm khi Ale xong.

| Thuật toán (đợt chính, cap 5% gộp) | DETECT (cap 1%) | SEGMENT (cap 5%) | MAP (cap 10%) | Mức vượt cap $\xi$ |
| ---------------------------------- | ---------------:| ----------------:| -------------:| ------------------:|
| `ALL_LOCAL + EDF`                  | 9,16%           | 33,10%           | 69,63%        | 95,89 pp           |
| `ALL_UAV + EDF`                    | 22,68%          | 91,82%           | 12,54%        | 111,04 pp          |
| `RANDOM + EDF`                     | 2,91%           | 14,52%           | 15,81%        | 17,24 pp           |
| `THRESHOLD_5 + EDF`                | 2,03%           | 10,32%           | 2,16%         | 6,35 pp            |
| `SHORTEST_FINISH + EDF`            | 4,65%           | 5,89%            | 0,25%         | 4,54 pp            |
| `DEADLINE_ENERGY + EDF`            | 1,56%           | 13,57%           | 0,29%         | 9,13 pp            |
| Tiết kiệm năng lượng + CMA-ES      | 0,05%           | 6,15%            | 15,18%        | 6,33 pp            |

(Mức vượt tính từ số trung bình đã gộp ở bảng trên, nên chỉ là mức vượt của trung bình, không phải trung bình mức vượt của từng seed.)

### Slide 10d — Kết quả chính: CMA-ES với cap DVR theo lớp **(đang chạy)**

**Chưa có số liệu hợp lệ.** Gồm CMA-ES (mục tiêu cap 1/5/10%, mã hóa lời giải 17 tham số, 10 seed) và Ale-DQN có trọng số ưu tiên (5 seed), checkpoint chọn trên selection-v1, VAL báo cáo một lần sau khi đóng băng checkpoint.

| Thuật toán                                 | DETECT      | SEGMENT     | MAP         | Mức vượt $\xi$ | J biên / tác vụ phát sinh |
| ------------------------------------------ | -----------:| -----------:| -----------:| --------------:| -------------------------:|
| Cap 5% gộp + CMA-ES (10 seed, mốc so sánh) | 0,05%       | 6,15%       | 15,18%      | 6,33 pp        | 15,89                     |
| `SHORTEST_FINISH + EDF` (mốc so sánh)      | 4,65%       | 5,89%       | 0,25%       | 4,54 pp        | 18,15                     |
| Cap theo lớp + CMA-ES (10 seed)            | (đang chạy) | (đang chạy) | (đang chạy) | (đang chạy)    | (đang chạy)               |
| Ale-DQN có ưu tiên (5 seed)                | (đang chạy) | (đang chạy) | (đang chạy) | (đang chạy)    | (đang chạy)               |

**Cách đọc khi có số.** Mốc so sánh là bảng ở Slide 10c. Ngưỡng đăng ký trước: mức vượt trung bình $\xi \le 1$ pp trên VAL và J không cao hơn run cap 5% gộp quá 0,5 J. Báo cáo trung bình ± độ lệch chuẩn giữa seed và hiệu ghép cặp với `SHORTEST_FINISH`. Vượt cap nhỏ được chấp nhận, nhưng phải báo cáo thành số điểm phần trăm vượt từng lớp. Nếu SEGMENT < 5% không khả thi (mọi policy vượt), đó là kết quả cần báo cáo, không phải lỗi thí nghiệm.

**Sweep siêu tham số (đang chạy).** Đổi một yếu tố mỗi lần quanh σ0 = 0,2, λ = 24, 16 episode (σ0 ∈ {0,05; 0,1; 0,4; 0,8}, λ ∈ {8, 12, 48, 60}, episode ∈ {2, 4, 8, 32}), 3 seed ghép cặp (5–7) trên selection-v1. Một giá trị chỉ được xem là "đáng thử tiếp" nếu J thấp hơn tham chiếu ≥ 0,1 J và $\xi \le 1$ pp ở cả 3/3 seed; với n = 3 đây chỉ là sàng lọc, chưa đủ để khẳng định cấu hình tốt hơn. Các tham số tốc độ học nội bộ của CMA-ES không sweep.

### Slide 11 — Đánh đổi về độ trễ và tác động của mã hóa lời giải gọn

- **Độ trễ và năng lượng toàn hệ thống.** Trên VAL (trung bình các seed): độ trễ trung bình / P95 của tác vụ hoàn thành là 5,88 / 23,1 s với `SHORTEST_FINISH`, và 6,38 / 30,9 s với CMA-ES, tức policy học được đổi thêm khoảng 7–8 s ở P95 để lấy năng lượng. Năng lượng biên mỗi tác vụ đúng hạn giảm từ 19,01 J xuống 16,74 J (CMA-ES). Năng lượng **toàn hệ thống** mỗi tác vụ đúng hạn gần như không đổi (≈530 J ở cả hai nhóm) vì điện đẩy của UAV chiếm gần hết, nên mức tiết kiệm 2 J chỉ là phần biên (CPU + truyền nhận), không phải phần lớn năng lượng bay. CMA-ES gửi lên UAV khoảng 47–50% tác vụ (so với 23% của `SHORTEST_FINISH`) và không episode nào UAV hết pin trong horizon. DVR theo lớp: CMA-ES gần như không vi phạm DETECT (0,05%) nhưng vi phạm MAP 14,7% (so với 0,24%), tức tiết kiệm năng lượng bằng cách hy sinh lớp MAP. P95 là trung bình P95 của từng episode. [Bảng phụ](val-report/summary.md)
- **Giới hạn của mã hóa lời giải.** Policy tuyến tính không biểu diễn được luật điều kiện kiểu `DEADLINE_ENERGY` (cả hai bên đều kịp hạn thì chọn bên ít năng lượng) và không có đặc trưng hiệu như thời gian còn lại trừ thời gian xong. Có thể thêm đặc trưng dẫn xuất làm biến thể thí nghiệm sau.
- **Siêu tham số.** Sweep σ0 / λ / số episode chạy lại trên tập selection dưới mục tiêu cap theo lớp (12 cấu hình × 3 seed, mỗi lần đổi một yếu tố; Slide 10d) **(đang chạy)**. Các tham số tốc độ học nội bộ của CMA-ES (c_σ, c_c, c₁, c_μ) không sweep vì pycma đặt theo số chiều và μ_eff.

## 7. Bình luận

### Slide 12 — Ý nghĩa, giới hạn và bước xác nhận

- **Ý nghĩa.** Câu hỏi chính là liệu có giảm được năng lượng biên khi từng lớp tác vụ phải đạt cap DVR theo mức khẩn. Phương pháp Tiết kiệm năng lượng đánh đổi một phần độ trễ để giảm điện xử lý và truyền nhận trong giới hạn cap đã đặt; kết quả cap theo lớp **(đang chạy)** chưa có kết luận.
- **Phạm vi.** Bằng chứng đến từ mô phỏng một UAV làm nút biên với quỹ đạo cố định. Đề tài không dùng tập holdout cuối; kết quả báo cáo là trên development validation.
- **Ngoài phạm vi hiện tại (chưa thử).** Đường bay thích ứng theo nhu cầu (quỹ đạo luôn cố định và độc lập với policy), hành động từ chối tác vụ, tuổi thọ pin và hết pin (pin không cạn trong horizon nên chưa so sánh được), mất kết nối ngoài tầm phủ (kênh LoS không có giới hạn tầm), tải nền, nhiều UAV và tần số CPU thay đổi. Mọi kết luận chỉ áp dụng cho bài toán chọn `LOCAL`/`UAV` với một UAV bay vòng cố định.
- **Độ ưu tiên.** Đợt cap 5% gộp chỉ ràng buộc DVR trung bình nên chưa phản ánh mức khẩn khác nhau của ba lớp (MAP bị hy sinh); thí nghiệm cap theo lớp (Slide 10d) đang chạy và **chưa có kết luận**. Các lớp, tỷ lệ, deadline, độ ưu tiên và cap là giả định; chưa có thông tin từ chuyên gia ứng phó thiên tai để xác nhận cap 1/5/10%. Với 10 seed một optimizer, kết luận chỉ về CMA-ES, không so sánh được với các optimizer khác.
- **Mức độ khó.** Heuristic mạnh nhất đã gần ngưỡng 5% (4,73%), nên phần cải thiện của phương pháp là năng lượng biên (−2,2 J trên 18,15 J) trong vùng đã thỏa ràng buộc, còn năng lượng toàn hệ thống gần như không đổi.
- **Phạm vi đánh giá.** Kết quả báo cáo trên development validation, tập không dùng để chọn lựa nào, gồm 5 bố trí nên khoảng tin cậy có thể hẹp hơn thực tế.

**Câu kết để nói (cập nhật khi có số)**

> “Câu hỏi của đề tài là giảm năng lượng biên khi mỗi lớp tác vụ phải đạt cap DVR riêng 1/5/10% theo mức khẩn. Mọi lựa chọn đều làm trên tập selection riêng, còn development validation chỉ để báo cáo. Baseline mạnh nhất là `SHORTEST_FINISH` với EDF. Kết quả của policy 17 tham số học bằng CMA-ES với cap theo lớp, so với baseline này và với E2E-DQN có ưu tiên, sẽ được báo cáo sau khi chạy xong và hiện chưa phải kết luận.”
