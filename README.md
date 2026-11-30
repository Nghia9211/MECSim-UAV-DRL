# MECSim-UAV-DRL

Môi trường nghiên cứu **energy-aware edge offloading cho UAV disaster analytics**
với một UAV. Cây active chỉ giữ kernel và thí nghiệm v2; implementation
paper/lifetime và các campaign v1 đã được loại bỏ và còn truy xuất tại tag
`v1-final`.

## Phạm vi hiện tại

- Mỗi task ảnh chọn `LOCAL` hoặc `UAV`.
- Uplink, hàng đợi CPU UAV, scheduling và downlink được mô phỏng theo thời gian.
- Chỉ số chính: deadline violation ratio (DVR), năng lượng biên trên task đúng hạn,
  mean/P95 latency và UAV lifetime có ghi rõ censoring.
- RescueNet cung cấp phân phối kích thước ảnh cho lớp `SEGMENT`; các deadline và
  tham số compute chưa đo được đều được ghi là giả định.

Tài liệu chính:

- [Mô hình v2](docs/v2/MODEL.md)
- [Mô hình v2.1](docs/v2/MODEL_V21.md)
- [Hiệu chuẩn v2.1](docs/v2/CALIBRATION_V21.md)
- [Kết quả baseline](docs/v2/RESULTS_BASELINES.md)
- [Kết quả RL](docs/v2/RESULTS_V21_RL.md)
- [Kết quả H6-evo](docs/v2/RESULTS_H6_EVO.md)
- [Quy ước đánh giá](PureEdgeSim/uav/EVALUATION_METRICS.md)
- [Theo dõi yêu cầu luận văn](THESIS_REQUIREMENTS.md)

## Thành phần active

```text
PureEdgeSim/uav/mec/       Java simulation kernel và runner
drl/mec_env.py             Gym bridge cho quyết định offloading
drl/mec_rl.py              PPO training/evaluation
drl/mec_evo.py             CMA-ES, GA và DE
experiments/               Cấu hình thí nghiệm có hypothesis/gate
scripts/verify_mec.py      Independent verifier
scripts/mec_report.py      Tổng hợp báo cáo
docs/v2/                   Đặc tả, hiệu chuẩn và kết quả
```

Chạy một H6/H7 evolutionary run an toàn, không xóa hoặc ghi đè output:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/run-evo.ps1 -Mode h7 `
  -Output target/smoke/h7-smoke-UNIQUE -Algorithm cmaes -Smoke -Offline
```

Linux dùng `bash scripts/run-evo.sh h7 --output target/smoke/h7-smoke-UNIQUE
--algo cmaes --smoke --offline`. Xem [runner contract](docs/v2/EVOLUTIONARY_RUNNERS.md).

## Kiểm thử

Yêu cầu: JDK 17, Maven và Python 3.11 với dependencies trong
[`drl/requirements.txt`](drl/requirements.txt).

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/build-mec.ps1 -Offline
mvn -o test
.\.venv-drl\Scripts\python.exe -m unittest discover -s drl -p "test_mec*.py" -t .
```

## Smoke test v2

```powershell
mvn -o -q compile exec:java "-Dexec.mainClass=uav.mec.MecRunner" "-Dexec.args=experiments/smoke.json --smoke"
.\.venv-drl\Scripts\python.exe scripts/verify_mec.py target/smoke/smoke
```

Output campaign đặt tại `target/mec/<config-name>/`; output smoke đặt tại
`target/smoke/`. Dữ liệu raw và output chạy không được commit.

## Lịch sử v1

`PaperSimulation`, dataset evaluator cũ, `uav.offloading`, `uav.scheduling`,
các campaign DRL và dashboard tương ứng không còn trong nhánh active. Khi cần kiểm
tra tái hiện Azfar hoặc kết quả lịch sử:

```powershell
git switch --detach v1-final
```

Không trộn kết quả v1 với benchmark v2 vì action, workload, objective và metric
không giống nhau.
