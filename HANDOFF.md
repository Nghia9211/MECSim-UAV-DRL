# Handoff — Energy-aware edge offloading cho UAV disaster analytics

Cập nhật lúc **19:42 ngày 30/11/2026, giờ Việt Nam**.

## Đọc trước khi tiếp tục

- Repo local `D:/Document/AgenticCode/uav/MECSim`. Đọc [AGENTS.md](AGENTS.md) và [tracker luận văn](THESIS_REQUIREMENTS.md) trước khi sửa hoặc chạy thí nghiệm.
- Nhánh local `feat/mec-v2`, HEAD `684b9149bd7c56631764c19ee531dcd755b932e5`, đi trước remote-tracking ref 11 commit tại lúc kiểm tra. Working tree có thay đổi và tệp mới từ nhiều thí nghiệm. Giữ chúng khi tiếp tục.
- Server `dc_2_user01`. Checkout riêng của campaign 17 tham số là `~/MECSim-UAV-DRL-h7-reduced-v1`. Checkout `~/MECSim-UAV-DRL-h7-bcaec9e` giữ kết quả 20 tham số. Checkout 17 tham số được dựng từ commit trên với patch tối thiểu cho mã hóa rút gọn và test. Bản patch và mã băm nguồn nằm trong `target/mec/h7-reduced-full-campaign-v1/` trên server.
- Người dùng đã duyệt tạm bản nháp 12 slide và yêu cầu giữ ở Markdown. Dùng **Ưu tiên deadline** thay cho H6 và **Tiết kiệm năng lượng có ràng buộc deadline** thay cho H7 trong bài thuyết trình. [Bản nháp](docs/UAV_OFFLOADING_PRESENTATION_DRAFT.md)

## Bài toán và cách đánh giá

Chọn `LOCAL` hay `UAV` khi từng tác vụ phân tích thiên tai đến. Thí nghiệm chính cố định quỹ đạo, CPU và EDF. Tối thiểu hóa tổng năng lượng CPU, truyền và nhận dữ liệu chia cho tổng tác vụ phát sinh, dưới ràng buộc **DVR trung bình ≤ 5%**. DVR là trung bình tỷ lệ vi phạm của từng episode. Năng lượng toàn hệ thống bao gồm điện nền và động cơ, được báo riêng.

Policy tuyến tính dùng **16 đặc trưng và một hệ số chặn**, tổng **17 tham số**. Mã hóa giữ hai cờ lớp với `MAP` làm tham chiếu, suy ra ưu tiên từ loại tác vụ và giữ kiểm tra UAV hết pin ngoài hàm điểm. Phép chuyển checkpoint từ 20 sang 17 tham số cho cùng quyết định và chỉ số trên hai cặp thử. Huấn luyện lại 17 tham số đã được đánh giá nhiều seed.

- **Seed huấn luyện** chọn luồng RNG của optimizer và lịch kịch bản huấn luyện. Mọi policy đã huấn luyện được đánh giá trên cùng 150 cặp development.
- **20 cặp chọn checkpoint** nằm trong **150 cặp development validation** gồm 5 layout × 30 task seed. Kết quả hiện tại là validation.
- **Final holdout** có 150 cặp riêng. Trạng thái **SEALED**, chưa chạy tại lúc kiểm tra. Giữ trạng thái này cho đến khi chốt phương pháp và protocol.

[Mã hóa và tham số](docs/v2/CMA_ES_HYPERPARAMETERS.md) · [Protocol campaign 17 tham số](experiments/h7-reduced-full-campaign-v1.json) · [Manifest final holdout](experiments/final-holdout-v1.json)

## Kết quả đã hoàn tất

### Campaign chính, cấu hình mốc `0,2 / 24 / 16`

| Phương pháp | Seed | DVR | Năng lượng biên / tác vụ phát sinh |
|---|---:|---:|---:|
| `SHORTEST_FINISH + EDF` | — | 4,73% | 18,15 J |
| `DEADLINE_ENERGY + EDF` | — | 6,72% | 19,33 J |
| Ưu tiên deadline + CMA-ES | 5 | **0,26%** | 18,02 J |
| Ale E2E-DQN thích nghi | 5 | 5,84% | 18,25 J |
| **Tiết kiệm năng lượng + CMA-ES** | 10 | 4,86% | **15,93 J** |
| Tiết kiệm năng lượng + GA | 10 | 4,80% | 16,37 J |
| Tiết kiệm năng lượng + DE | 10 | 4,75% | 16,33 J |

Cả ba optimizer Tiết kiệm năng lượng đạt DVR ≤ 5% và có CI 95% theo cặp xác nhận giảm năng lượng so với `SHORTEST_FINISH` ở **10/10 seed**. CMA-ES giảm **12,2% năng lượng biên**, P95 của tác vụ hoàn thành tăng **23,13 → 31,72 s**. Năng lượng toàn hệ thống trên mỗi tác vụ đúng hạn gần như ngang nhau (**530,46 → 530,28 J**). Đợt đánh giá gồm **6.300 episode**, verifier **PASS 42 trace**.

So sánh CMA-ES 20 và 17 tham số cho **15,96 → 15,93 J** và DVR **4,81% → 4,86%**. So từng seed, 5 CI nghiêng về bản 17, 4 nghiêng về bản 20, 1 chưa phân biệt được. Bằng chứng ủng hộ mã hóa gọn với hiệu quả validation tương đương.

[Kết quả chính](target/mec/h7-reduced-full-campaign-v1-dc2/core-methods.csv) · [Khoảng tin cậy](target/mec/h7-reduced-full-campaign-v1-dc2/paired.csv) · [17 so với 20 tham số](target/mec/h7-reduced-full-campaign-v1-dc2/reduced-vs-full-same-seed.csv)

### Sweep CMA-ES 17 tham số

- **17 cấu hình × 5 seed (5–9)**, gồm 80 lượt mới và 5 lượt mốc dùng lại. Mỗi lượt có **57.600 episode huấn luyện**.
- Lưới 3 × 3 kết hợp `sigma0` và population. Các lượt bổ sung cho đủ 5 mức mỗi tham số. `sigma0`: 0,05/0,1/0,2/0,4/0,8. Population: 8/12/24/48/60. Kịch bản mỗi ứng viên: 4/8/16/32/40.
- **Cấu hình được chọn `0,2 / 24 / 4`** đạt **4,75% DVR**, **15,78 J/tác vụ phát sinh**, đạt ngưỡng và có CI giảm năng lượng so với mốc ở **5/5 seed**. Mốc cùng nhóm seed `0,2 / 24 / 16` đạt **4,85% và 15,97 J**. Cấu hình **40 kịch bản/ứng viên** có DVR thấp nhất, **4,43%**, nhưng dùng **16,19 J**.
- Với mỗi thế hệ, 24 ứng viên chạy cùng 4 kịch bản, thành **96 episode/thế hệ**. Ngân sách 57.600 episode cho **600 thế hệ**. Giữ số lượt mô phỏng bằng nhau để so cách phân bổ ngân sách giữa chất lượng chấm ứng viên và số lần cập nhật.
- Sweep hoàn tất lúc **18:59 ngày 30/11, giờ Việt Nam**, verifier **PASS 87 trace** trên 13.050 episode đánh giá. Phân biệt kết quả **5 seed của sweep** với kết quả **10 seed của cấu hình mốc** trong bảng chính.

[Bảng đủ 17 cấu hình](target/mec/h7-reduced-full-campaign-v1-dc2/sweep-settings-summary.csv) · [Bảng 5 mức](target/mec/h7-reduced-full-campaign-v1-dc2/sweep-five-levels.csv) · [Kiểm chứng sweep](target/mec/h7-reduced-full-campaign-v1-dc2/sweep-verification.json)

## Việc đang chạy — đánh đổi năng lượng và DVR

- Session `tmux`: **`uav-h7-energy-dvr-tradeoff-v1`**. Output trên server: **`~/MECSim-UAV-DRL-h7-reduced-v1/target/mec/h7-energy-dvr-tradeoff-v1`**.
- Khởi động **19:22 ngày 30/11, giờ Việt Nam**. Lần kiểm tra **19:42** thấy **0/30 lượt mới hoàn tất**, bốn lượt ngưỡng 1% đã chạy và session còn mở. Đây là ảnh chụp tiến độ, cần kiểm tra lại khi mở phiên mới.
- Chỉ thay ngưỡng DVR **1%, 2%, 3%, 4%, 5%, 6%, 8%**. Giữ cấu hình `0,2 / 24 / 4`, 57.600 episode và seed 5–9. Dùng lại 5 lượt ở ngưỡng 5%, huấn luyện 30 lượt mới.
- Đánh giá trên cùng 150 cặp development. So chênh lệch năng lượng theo cặp với ngưỡng 5% **cùng seed**. Điểm có ít nhất **4/5 seed đạt ngưỡng** đủ điều kiện xét đường biên mô tả. Báo toàn bộ điểm, kể cả điểm vượt ngưỡng hoặc bị trội.

[Protocol trade-off](experiments/h7-energy-dvr-tradeoff-v1.json)

Kiểm tra bằng PowerShell:

```powershell
ssh -o BatchMode=yes dc_2_user01 'cd ~/MECSim-UAV-DRL-h7-reduced-v1/target/mec/h7-energy-dvr-tradeoff-v1; grep -c "^FINISH .*exit=0" campaign.log; tail -20 campaign.log; if test -f exit-code.txt; then cat exit-code.txt; fi; tmux has-session -t uav-h7-energy-dvr-tradeoff-v1 2>/dev/null'
```

## Thứ tự tiếp tục

1. Kiểm tra campaign hiện tại. Nếu đã kết thúc, xác nhận **30/30 lượt mới exit 0**, marker tổng exit 0, verifier của development validation PASS và có đủ 7 ngưỡng × 5 seed.
2. Tải `dvr-cap-summary.csv`, `dvr-cap-per-seed.csv`, `baseline-context.csv` và `development-validation/{summary.csv,paired.csv,verification.json}` vào `target/mec/h7-energy-dvr-tradeoff-v1-dc2/` ở máy local. Giữ bảng từng seed khi tổng hợp.
3. Trình bày DVR **thực đo** trên trục ngang và năng lượng biên/tác vụ phát sinh trên trục dọc. Ghi ngưỡng đã huấn luyện, số seed đạt, CI theo cặp và điểm không bị phương án khác vượt đồng thời ở cả hai chỉ số. Có thể đưa bảng hoặc biểu đồ vào bản nháp nếu người dùng muốn cập nhật.
4. Ghi trạng thái thực tế vào tracker. Các mục liên quan gồm YC02, YC03, YC05, YC08–YC10 và YC12.

Phần đường bay là mở rộng riêng. Pilot hai cụm đổi tải cho vòng 100 m + Tiết kiệm năng lượng **7,21% DVR sau khi chuyển cụm**, so với **7,98%** ở CMA-ES chỉ học hướng tốt nhất. Policy bay thích ứng dùng nhiều điện hơn. Có thể giữ ở slide dự phòng. [Pilot chuyển cụm](target/smoke/switching-demand-flight-pilot-v1/post-switch.csv)
