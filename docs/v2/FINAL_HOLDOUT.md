# Final holdout v1

## Trạng thái

`final-holdout-v1` được đăng ký ngày 2026-11-25 và đang **SEALED**. Không có
episode mô phỏng nào được chạy trên partition này trong lúc tạo hoặc kiểm thử.
Manifest: [`experiments/final-holdout-v1.json`](../../experiments/final-holdout-v1.json).

- 5 layout seed: `[3000, 3005)`
- 30 task seed: `[3000000, 3000030)`
- Cartesian product theo layout-major order: 150 episode
- SHA-256 canonical pairs:
  `56f57ab39298f6b80bc1bd0a2cc1fa31d805770eeb1041ec96adc4b18975f02e`

Các dải này nằm ngoài training (`layout 1000..1999`, task `1e6..2e6`), validation
(`layout 50..54`, task `500..529`) và evaluation-v21 lịch sử (`layout 200..204`,
task `2000..2029`). Tìm kiếm cây tracked trước khi đăng ký không thấy các seed mới.

## Seal enforcement

`drl.mec_rl`, `drl.mec_evo` và `drl.mec_ale2021` đều mặc định trỏ tới manifest
này. Evaluator kiểm tra hash rồi từ chối chạy nếu status không phải `READY`.
Nếu ghép heuristic baselines vào learned-policy run, tên partition và SHA-256 của
baseline manifest phải khớp; evaluator không còn sao chép rows từ evaluation-v21.

Unit test được phép đọc ranges và hash nhưng không gọi Java simulator. Việc đó
không phải “mở kết quả”; mở nghĩa là chạy policy trên các episode này.

## Quy tắc mở đúng một lần

Chỉ sau khi hoàn tất training/tuning:

1. commit toàn bộ source, config, checkpoint-selection rule và danh sách policy;
2. ghi các commit/checkpoint hash vào handoff;
3. trong một commit riêng, đổi `status` từ `SEALED` thành `READY`, không đổi ranges
   hoặc SHA-256;
4. chạy toàn bộ baselines và policy trên cùng 150 pairs, lưu partition hash trong
   mọi manifest, rồi chạy verifier/report;
5. không sửa thuật toán theo kết quả. Nếu sửa, đăng ký một holdout khác trước khi
   chạy và coi `final-holdout-v1` chỉ là development evidence.

`evaluation-v21` được giữ làm bằng chứng lịch sử nhưng **RETIRED cho final claim**.
