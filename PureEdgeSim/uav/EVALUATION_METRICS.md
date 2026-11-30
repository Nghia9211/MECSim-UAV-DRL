# Quy ước đánh giá UAV MEC v2

Áp dụng cho mọi baseline và thuật toán mới chạy trên package `uav.mec`.

## Chỉ số bắt buộc

1. **DVR** = 1 − số task hoàn thành đúng hạn / tổng task sinh ra.
   Reject, drop, hết pin, hết hạn và chưa xong đều là vi phạm.
2. **Năng lượng biên trên task đúng hạn** = tổng CPU + TX + RX của mọi nút /
   số task đúng hạn. Không có task thành công thì ghi `NA`, không ghi 0.
3. **Năng lượng toàn hệ thống trên task đúng hạn** = năng lượng biên + bay +
   idle/hover chia số task đúng hạn. Luôn báo cạnh năng lượng biên.
4. **Latency mean/P95** = thời điểm kết quả về thiết bị − thời điểm task đến,
   chỉ trên task hoàn thành; báo kèm số hoàn thành và DVR.
5. **Lifetime UAV** = thời điểm UAV hết pin. Nếu UAV sống tới horizon, báo
   `>= horizon` và đánh dấu censored, không coi đó là thời điểm cạn pin.

Chỉ số hỗ trợ: tổng năng lượng, năng lượng UAV, số task đúng hạn, DVR theo lớp,
tỷ lệ offload, mean/max queue length và runtime mỗi quyết định. V2 hiện không có
background workload nên background DVR phải ghi `unavailable`.

## So sánh thuật toán

- Ghép cặp theo `layout_seed` và `task_seed`; workload hash phải giống nhau.
- Không đổi model/config khi so policy. Nếu đổi giả định, tăng version và chạy lại
  toàn bộ baseline tương ứng.
- Tổng hợp DVR và latency theo episode; năng lượng/task là tỷ số tổng trên tổng.
- Báo từng mức tải/kịch bản, không chỉ báo trung bình gộp.
- Dùng khoảng tin cậy bootstrap ghép cặp 95%; nếu kiểm định nhiều cặp phải ghi
  phương pháp hiệu chỉnh multiple testing.
- Không dùng một weighted score chưa đăng ký trước để che đánh đổi DVR–năng lượng.

## Quy trình bắt buộc

```powershell
mvn -o test
.\.venv-drl\Scripts\python.exe -m unittest discover -s drl -p "test_mec*.py" -t .
.\.venv-drl\Scripts\python.exe scripts/verify_mec.py target/mec/<run>
.\.venv-drl\Scripts\python.exe scripts/mec_report.py target/mec/<run>
```

Chỉ tổng hợp full trace sau khi independent verifier PASS. PASS chỉ chứng minh
sổ sách khớp implementation, không chứng minh mô hình giống hệ thống thực.
