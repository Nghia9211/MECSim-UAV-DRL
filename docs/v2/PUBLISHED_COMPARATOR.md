# Published comparator: Ale et al. (2021) adaptation

## Kết luận lựa chọn

Comparator được chọn là E2E-DQN trong L. Ale et al., *Delay-aware and
Energy-Efficient Computation Offloading in Mobile Edge Computing Using Deep
Reinforcement Learning* (2021), [arXiv:2103.07811](https://arxiv.org/abs/2103.07811).
Bài dùng task có kích thước dữ liệu, số cycle và deadline; trạng thái chứa task,
queue/server và tốc độ truyền; reward cân bằng hoàn thành đúng hạn với năng lượng.

Đây là **adaptation**, không phải reproduction. Bài gốc chọn MEC server và CPU
frequency. v2 chỉ cho comparator chọn `LOCAL` hoặc `UAV` cho từng task; EDF,
admission, tần số CPU và quỹ đạo UAV bị khóa giống mọi baseline. Vì vậy comparator
không có thêm quyền quyết định, thông tin tương lai hoặc workload riêng.

## Ánh xạ có thể kiểm tra

| Thành phần bài công bố | Ánh xạ trong v2 | Trạng thái |
|---|---|---|
| Task `(data size, cycles, deadline)` | bytes, estimated cycles, absolute deadline | Giữ |
| Queue/server state và transfer speed | backlog/task count, local/UAV finish forecast, distance/uplink state | Giữ bằng causal observation chung |
| Chọn MEC server | chọn `LOCAL/UAV` | Thu hẹp về một UAV edge |
| Chọn CPU frequency | CPU cố định bởi model | Loại bỏ để giữ decision-right parity |
| DQN, replay, target network | Stable-Baselines3 DQN | Giữ họ thuật toán |
| 5 hidden layers `256-512-512-512-256`, batch 256, LR `5e-4`, gamma `0.9` | `drl/mec_ale2021.py` | Khóa theo bài |
| `(1-eta) beta1 F - eta beta2 log2(E) + C` | `(1-eta)F - eta log2(1+E/100J)` | Thích nghi có đăng ký |

`+1` tránh kỳ dị khi route dự báo không tiêu hao năng lượng trong bước hiện tại;
`100 J` là scale cố định, không học từ evaluation. Hằng số `C` không ảnh hưởng thứ
tự policy khi mọi episode có cùng số task phát sinh nên được bỏ. `eta=0.5` là mốc
đối chứng đăng ký trước, không được mô tả là hệ số tối ưu của bài gốc.

## Giới hạn claim

- Không gọi kết quả này là tái hiện số liệu hoặc SOTA của Ale et al.
- Không so reward thô giữa hai simulator; chỉ so DVR, J/task phát sinh, latency,
  censoring và lifetime trên cùng episode v2.
- Chưa chạy campaign. RNG đã tách và final holdout mới vẫn được niêm phong.
- Lệnh `validate` chỉ báo cáo năm checkpoint đã chọn trên 150 cặp development
  validation; nó không đọc hoặc mở final holdout.
- Full comparison cần 5 training seed độc lập, paired workload hashes và verifier.

Config đăng ký: [`experiments/published-comparator-ale2021.json`](../../experiments/published-comparator-ale2021.json).
