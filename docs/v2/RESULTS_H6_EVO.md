# H6-evo — kết quả evolutionary offloading

H6-evo là baseline mở rộng nội bộ cho quyết định `LOCAL/UAV` theo từng task trên mô hình v2.1. Tên này không phải “H6 quỹ đạo” trong tài liệu hiệu chuẩn cũ. Protocol được khóa tại [`experiments/h6-evo.json`](../../experiments/h6-evo.json).

## Thiết kế

- Một UAV có quỹ đạo tròn cho trước; scheduler cố định là preemptive EDF, không admission control.
- Policy nhận 19 feature và quyết định `LOCAL` hoặc `UAV`; không điều khiển quỹ đạo hay thứ tự EDF.
- CMA-ES linear, GA linear, DE linear và CMA-ES MLP8; mỗi nhóm 5 seed.
- Mỗi run dùng 57.600 training episode. Checkpoint chọn trên validation; evaluation gồm 150 cặp layout/workload giống nhau cho mọi policy.
- Fitness H6 chỉ giảm mean episode DVR. Năng lượng không nằm trong fitness và không được dùng để tuyên bố H6 là energy-aware.

## Kết quả evaluation-v21

| Phương pháp | Seed | DVR (%) | Marginal J/task phát sinh | Marginal J/task đúng hạn | Δ DVR so với SHORTEST_FINISH (điểm %) | 5/5 CI DVR < 0 |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| SHORTEST_FINISH | 1 baseline | 6,1189 | 18,3890 | 19,5613 | 0 | — |
| CMA-ES linear | 5 | **0,5075** | **18,3799** | **18,4714** | **−5,6115** | Có |
| GA linear | 5 | 0,6217 | 18,4051 | 18,5177 | −5,4973 | Có |
| CMA-ES MLP8 | 5 | 0,7029 | 18,7122 | 18,8420 | −5,4160 | Có |
| DE linear | 5 | 0,7390 | 18,6361 | 18,7719 | −5,3800 | Có |

Cả bốn nhóm đạt tiêu chí H6 đã đăng ký về DVR. CMA-ES linear giảm DVR mạnh nhất. Tuy nhiên marginal J/task phát sinh của CMA-ES linear chỉ thấp hơn baseline trung bình khoảng 0,05%; trong năm seed, hai CI hoàn toàn dưới 0, một CI hoàn toàn trên 0 và hai CI cắt 0. Vì vậy H6 không cung cấp bằng chứng ổn định về tiết kiệm năng lượng.

Mức giảm từ 548,25 xuống khoảng 517,95 total J/task đúng hạn chủ yếu đến từ số task đúng hạn tăng. Propulsion giống nhau do quỹ đạo cố định và UAV sống hết horizon trong 150/150 episode, nên không được kết luận kéo dài lifetime.

## Kiểm chứng và phạm vi bằng chứng

Verifier PASS trên 5.250 dòng episode, kiểm tra chi tiết 29.160 task outcome và 226.013 CPU/link segment, không có lỗi. PASS chỉ xác nhận bookkeeping theo `MODEL.md`, không xác nhận tham số mô phỏng sát phần cứng hoặc thiên tai thực tế.

Các artifact nhỏ được giữ trong Git:

- [Tổng hợp bốn nhóm](data/h6-evo-groups.csv)
- [Năm seed CMA-ES linear](data/h6-evo-cmaes-linear-seeds.csv)
- [Kết quả verifier](data/h6-evo-verification.json)
- [Hash và giới hạn provenance](data/h6-evo-provenance.json)

Raw episode, trace và checkpoint nằm trong `target/` và không commit vì kích thước lớn. Lần chạy gốc không ghi source hash; file provenance công bố rõ giới hạn này. Source hiện tại có regression test bảo đảm đường objective H6 vẫn truyền DVR thô vào optimizer. H7 là protocol mới cho objective energy-constrained, không thay nhãn kết quả H6.

Lần chạy H6 lịch sử dùng RNG `shared-v0`: optimizer và lịch scenario dùng chung
generator, nên cùng seed giữa CMA-ES/GA/DE không bảo đảm cùng chuỗi training pair.
Giới hạn này không làm thay đổi các paired evaluation rows đã báo cáo, nhưng làm
yếu phép so sánh hiệu quả huấn luyện giữa optimizer. Các run mới dùng
[`split-v1`](RNG_PROTOCOL.md); kết quả H6 cũ không được gắn nhãn lại.

## Kiểm tra từ clean checkout

Trên Windows, tạo Java classpath rồi chạy test bằng:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/build-mec.ps1 -Offline
.\.venv-drl\Scripts\python.exe -m unittest discover -s drl -p "test_mec*.py" -t .
```

Git-index checkout tạm ngày 2026-11-25 tự sinh `target/drl-classpath.txt` và `target/drl-java.txt`; 14/14 test PASS, exit code 0. File sinh trong `target/` không được commit.
