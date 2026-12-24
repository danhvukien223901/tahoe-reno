# Mô phỏng điều khiển tắc nghẽn TCP: cwnd theo Tahoe và Reno (Đề tài T6)

Bài giữa kỳ học phần Mạng máy tính. Chương trình Python mô phỏng theo từng RTT sự thay đổi của
`cwnd` và `ssthresh` trong hai thuật toán TCP Tahoe và Reno, rồi so sánh hiệu năng của chúng.

- Họ và tên: [điền họ tên]
- MSSV: [điền MSSV]

## Cấu trúc thư mục

| File | Nội dung |
|---|---|
| `tcp_cwnd_gon.py` | **Bản chính**, gọn (khoảng 50 dòng): mô phỏng, in bảng cwnd/ssthresh từng RTT, vẽ đồ thị |
| `tcp_cwnd_sim.py` | Bản mở rộng: thêm kịch bản mất gói ngẫu nhiên, khảo sát ngưỡng dup ACK, xuất CSV và PNG vào `ket_qua/` |
| `ket_qua/` | Đồ thị và bảng CSV dùng trong báo cáo |
| `environment.yml` | Môi trường micromamba/conda |
| `requirements.txt` | Danh sách thư viện cho pip/venv |

## Cài đặt và chạy

Chỉ cần Python 3.11 và `matplotlib`.

**Micromamba (Windows, Linux, Mac):**

```bash
micromamba create -f environment.yml -y
micromamba activate mang
python tcp_cwnd_gon.py
```

**venv + pip:**

```bash
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1   |   Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
python tcp_cwnd_gon.py
```

Muốn chạy bản mở rộng: `python tcp_cwnd_sim.py` (kết quả nằm trong thư mục `ket_qua/`).

## Mô hình

- Rời rạc theo từng RTT, đơn vị cwnd là MSS.
- Slow start: cwnd nhân đôi mỗi RTT cho tới `ssthresh`. Congestion avoidance: cwnd tăng 1 MSS mỗi RTT.
- Khi mất gói: `ssthresh = cwnd // 2` (cwnd tại lúc mất gói của chính thuật toán đó), sau đó:
  - **Tahoe:** mọi loại mất gói đều đặt `cwnd = 1`, quay lại slow start.
  - **Reno:** 3 dup ACK thì `cwnd = ssthresh` rồi congestion avoidance (fast recovery); timeout thì `cwnd = 1`.
- Mỗi dòng trong bảng là trạng thái **đầu RTT** đó.

Thay đổi kịch bản bằng cách sửa dòng `LOSS` ở đầu `tcp_cwnd_gon.py`, ví dụ
`LOSS = {7: "dup", 13: "timeout"}`.

## Kết quả chính

| Kịch bản | Tahoe (gói/RTT) | Reno (gói/RTT) |
|---|---|---|
| Mất gói cố định (RTT 12, 22: dup ACK; RTT 30: timeout), 40 RTT | 10,30 | 13,45 |
| Mất gói ngẫu nhiên p = 0,02, seed 42, 40 RTT | 7,35 | 8,40 |

Ví dụ minh hoạ (ssthresh đầu = 20, 3 dup ACK tại RTT 7 khi cwnd = 22): ssthresh mới = 11.
Từ RTT 8 đến 13 Tahoe gửi 38 gói, Reno gửi 81 gói.

Khảo sát ngưỡng dup ACK (1 đến 6, trung bình 300 seed): Tahoe không đổi (6,61 gói/RTT),
Reno giảm dần từ 8,38 xuống 7,33 khi ngưỡng tăng.

## Giới hạn của mô hình

- Cập nhật theo RTT, không theo từng ACK; bỏ qua cơ chế tăng tạm +3 MSS của fast recovery.
- Không có hàng đợi router, RTT cố định, một luồng, không có rwnd.
- Timeout không bị phạt thời gian chờ, nên "gói gửi/RTT" là tốc độ gửi, không phải goodput.

## Tài liệu tham khảo

- RFC 5681: TCP Congestion Control
- RFC 6928: Increasing TCP's Initial Window
- Kurose, Ross. Computer Networking: A Top-Down Approach
