"""
T6 - Mô phỏng điều khiển tắc nghẽn TCP: cwnd theo Tahoe và Reno.

MÔ HÌNH (rời rạc theo từng RTT, đơn vị cwnd là MSS)
- Mỗi RTT bên gửi gửi cwnd gói.
- Slow start (SS): cwnd nhân đôi mỗi RTT, bị chặn ở ssthresh. Chạm ssthresh thì sang CA.
- Congestion avoidance (CA): cwnd tăng 1 MSS mỗi RTT.
- Khi có gói mất trong một RTT, phân loại tín hiệu:
    * dupACK : số gói đến đúng SAU gói mất đầu tiên >= DUP_ACK_THRESHOLD (mặc định 3)
               -> mạng vẫn thông, mất lẻ tẻ (nhẹ)
    * timeout: không đủ gói phía sau để tạo ra đủ dup ACK -> coi như nghẽn nặng
- Phản ứng (cả hai đều đặt ssthresh = max(cwnd // 2, 2) TRƯỚC, rồi mới đặt cwnd):
    * Tahoe: mọi loại mất gói -> cwnd = 1, về SS.
    * Reno : dupACK  -> cwnd = ssthresh, vào CA (fast recovery)
             timeout -> cwnd = 1, về SS (giống Tahoe)

QUY ƯỚC GHI BẢNG: mỗi dòng là trạng thái ĐẦU RTT đó. Mất gói phát hiện trong RTT t
thì cwnd/ssthresh mới hiện ra ở dòng RTT t+1.

ĐƠN GIẢN HOÁ SO VỚI TCP THẬT (cần nêu trong báo cáo)
- Cập nhật theo RTT chứ không theo từng ACK; không mô phỏng +3 MSS của fast recovery.
- Không có hàng đợi router, RTT cố định, một luồng, không có rwnd.
- Timeout không bị phạt thời gian chờ (RTO), nên "gói gửi/RTT" là tốc độ gửi, không phải goodput.

Chạy:  python tcp_cwnd_sim.py
Kết quả: in bảng ra màn hình, lưu CSV và PNG vào thư mục ket_qua/

NGUỒN SỐ LIỆU CỦA BÁO CÁO
- Mục 4.1: kịch bản "luu_y_1"    -> ket_qua/luu_y_1.png, tổng gói RTT 8 đến 13 (38 và 81)
- Mục 4.2: kịch bản "co_dinh"    -> ket_qua/co_dinh.png
- Mục 4.3: kịch bản "ngau_nhien" -> ket_qua/ngau_nhien.png
- Mục 4.4: hàm sensitivity()     -> ket_qua/khao_sat_nguong.png
(Bản gọn tcp_cwnd_gon.py chỉ chạy lại kịch bản Lưu ý 1 với một đồ thị.)
"""
import csv
import os
import random
import sys
from statistics import mean

import matplotlib

matplotlib.use("Agg")  # lưu ảnh, không cần cửa sổ
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")  # để Windows in được tiếng Việt

# ============================== THAM SỐ ==============================
DUP_ACK_THRESHOLD = 3   # ngưỡng dup ACK do chuẩn TCP quy định (RFC 5681)
P_LOSS = 0.02           # xác suất mất từng gói (kịch bản ngẫu nhiên)
SEED = 42               # cố định seed để chạy lại ra y hệt
OUT_DIR = "ket_qua"

DUP, TIMEOUT = "dupACK", "timeout"

SCENARIOS = {
    # Kịch bản của Lưu ý 1: một lần mất gói duy nhất ở RTT 7 khi cwnd = 22
    "luu_y_1": {
        "title": "Lưu ý 1: ssthresh0 = 20, 3 dup ACK tại RTT 7",
        "rounds": 20, "ssthresh0": 20, "mode": "fixed",
        "events": {7: DUP},
    },
    # Kịch bản cố định nhiều lần mất gói: so sánh sạch, nhìn rõ cơ chế
    "co_dinh": {
        "title": "Mất gói cố định (RTT 12, 22: dup ACK; RTT 30: timeout)",
        "rounds": 40, "ssthresh0": 16, "mode": "fixed",
        "events": {12: DUP, 22: DUP, 30: TIMEOUT},
    },
    # Kịch bản ngẫu nhiên: gần thực tế hơn
    "ngau_nhien": {
        "title": f"Mất gói ngẫu nhiên, p = {P_LOSS}",
        "rounds": 40, "ssthresh0": 16, "mode": "random", "p": P_LOSS,
    },
}


# ============================ LÕI MÔ PHỎNG ============================
def detect_loss(cwnd, t, sc, rng, threshold):
    """Trả về None (không mất), DUP hoặc TIMEOUT cho RTT t."""
    if sc["mode"] == "fixed":
        return sc["events"].get(t)  # kịch bản cố định ghi sẵn loại sự kiện
    lost = [rng.random() < sc["p"] for _ in range(cwnd)]
    if not any(lost):
        return None
    first = lost.index(True)
    dup_acks = sum(1 for x in lost[first + 1:] if not x)  # gói đến đúng sau gói mất
    return DUP if dup_acks >= threshold else TIMEOUT


def simulate(variant, sc, seed=SEED, threshold=DUP_ACK_THRESHOLD):
    """Trả về (rows, tổng gói gửi). Mỗi row = (rtt, cwnd, ssthresh, pha, sự kiện)."""
    rng = random.Random(seed)
    cwnd, ssthresh, phase = 1, sc["ssthresh0"], "SS"
    rows, sent_total = [], 0

    for t in range(sc["rounds"]):
        event = detect_loss(cwnd, t, sc, rng, threshold)
        rows.append((t, cwnd, ssthresh, phase, event or "-"))
        sent_total += cwnd

        if event is None:                       # mạng ổn: tăng cwnd
            if phase == "SS":
                cwnd = min(cwnd * 2, ssthresh)  # nhân đôi nhưng bị chặn ở ssthresh
                if cwnd >= ssthresh:
                    phase = "CA"                # quy ước: chạm ngưỡng thì gán nhãn CA
            else:
                cwnd += 1
        else:                                   # mất gói
            ssthresh = max(cwnd // 2, 2)        # BƯỚC 1: ssthresh = cwnd/2 (cả hai giống nhau)
            if variant == "reno" and event == DUP:
                cwnd, phase = ssthresh, "CA"    # Reno + dupACK: fast recovery
            else:
                cwnd, phase = 1, "SS"           # Tahoe (mọi loại) hoặc Reno + timeout
    return rows, sent_total


# ============================ IN BẢNG / LƯU CSV ============================
def print_side_by_side(sc, tahoe, reno):
    print(f"\n=== {sc['title']} ===")
    print(f"{'RTT':>3} | {'Tahoe cwnd':>10} {'ssthresh':>8} {'pha':>3} | "
          f"{'Reno cwnd':>9} {'ssthresh':>8} {'pha':>3} | sự kiện")
    for a, b in zip(tahoe, reno):
        print(f"{a[0]:>3} | {a[1]:>10} {a[2]:>8} {a[3]:>3} | "
              f"{b[1]:>9} {b[2]:>8} {b[3]:>3} | {a[4]}")


def save_csv(name, variant, rows):
    path = os.path.join(OUT_DIR, f"{name}_{variant}.csv")
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["RTT", "cwnd", "ssthresh", "pha", "su_kien"])
        w.writerows(rows)


# ================================ ĐỒ THỊ ================================
def plot_scenario(name, sc, tahoe, reno):
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.3), sharey=True)
    x = [r[0] for r in tahoe]

    # (1) so sánh cwnd hai thuật toán
    ax = axes[0]
    ax.plot(x, [r[1] for r in tahoe], "o-", label="Tahoe", markersize=4)
    ax.plot(x, [r[1] for r in reno], "s--", label="Reno", markersize=4)
    ax.set_title("So sánh cwnd")

    # (2), (3) cwnd và ssthresh của từng thuật toán
    for ax, rows, label in ((axes[1], tahoe, "Tahoe"), (axes[2], reno, "Reno")):
        ax.plot(x, [r[1] for r in rows], "o-", markersize=4, label="cwnd")
        ax.step(x, [r[2] for r in rows], where="post", color="gray",
                ls="--", label="ssthresh")
        ax.set_title(f"{label}: cwnd và ssthresh")

    for ax in axes:
        if sc["mode"] == "fixed":
            for t in sc["events"]:
                ax.axvline(t, color="red", ls=":", lw=0.9)
        ax.set_xlabel("RTT")
        ax.xaxis.set_major_locator(MaxNLocator(integer=True))
        ax.grid(True, alpha=0.4)
        ax.legend()
    axes[0].set_ylabel("MSS")
    fig.suptitle(sc["title"])
    fig.tight_layout()
    path = os.path.join(OUT_DIR, f"{name}.png")
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


# ===================== KHẢO SÁT: ĐỔI NGƯỠNG DUP ACK =====================
def sensitivity(thresholds=range(1, 7), n_seeds=300, rounds=100):
    """Trung bình trên nhiều seed: ngưỡng dup ACK ảnh hưởng Tahoe/Reno ra sao."""
    sc = {"rounds": rounds, "ssthresh0": 16, "mode": "random", "p": P_LOSS}
    table = []
    for k in thresholds:
        rate = {}
        for variant in ("tahoe", "reno"):
            rate[variant] = mean(
                simulate(variant, sc, seed=s, threshold=k)[1] / rounds
                for s in range(n_seeds))
        events = [r[4] for s in range(n_seeds)
                  for r in simulate("reno", sc, seed=s, threshold=k)[0] if r[4] != "-"]
        dup_share = events.count(DUP) / len(events) if events else 0.0
        table.append((k, rate["tahoe"], rate["reno"], dup_share))
    return table


def plot_sensitivity(table, n_seeds):
    ks = [r[0] for r in table]
    fig, ax = plt.subplots(figsize=(7, 4.3))
    ax.plot(ks, [r[1] for r in table], "o-", label="Tahoe")
    ax.plot(ks, [r[2] for r in table], "s--", label="Reno")
    ax.axvline(DUP_ACK_THRESHOLD, color="gray", ls=":", label="ngưỡng chuẩn = 3")
    ax.set_xlabel("Ngưỡng dup ACK")
    ax.set_ylabel("Gói gửi trung bình / RTT")
    ax.set_title(f"Ảnh hưởng của ngưỡng dup ACK (p = {P_LOSS}, TB {n_seeds} seed)")
    ax.grid(True, alpha=0.4)
    ax.legend()
    fig.tight_layout()
    path = os.path.join(OUT_DIR, "khao_sat_nguong.png")
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


# ================================== MAIN ==================================
def main():
    os.makedirs(OUT_DIR, exist_ok=True)

    for name, sc in SCENARIOS.items():
        tahoe, sent_t = simulate("tahoe", sc)
        reno, sent_r = simulate("reno", sc)
        if sc["mode"] == "fixed":
            print_side_by_side(sc, tahoe, reno)
        else:
            print(f"\n=== {sc['title']} (seed {SEED}) ===")
            print("Bảng chi tiết nằm trong file CSV (hai thuật toán gặp chuỗi mất gói khác nhau).")
        n = sc["rounds"]
        print(f"Gói gửi trung bình/RTT: Tahoe {sent_t / n:.2f} | Reno {sent_r / n:.2f}")
        save_csv(name, "tahoe", tahoe)
        save_csv(name, "reno", reno)
        print("Đã lưu", plot_scenario(name, sc, tahoe, reno))

    # Mốc so sánh riêng cho Lưu ý 1: tổng gói gửi từ RTT 8 đến 13
    sc = SCENARIOS["luu_y_1"]
    t_rows, _ = simulate("tahoe", sc)
    r_rows, _ = simulate("reno", sc)
    t_sum = sum(r[1] for r in t_rows[8:14])
    r_sum = sum(r[1] for r in r_rows[8:14])
    print(f"\nLưu ý 1: tổng gói gửi RTT 8 đến 13: Tahoe {t_sum}, Reno {r_sum}, chênh {r_sum - t_sum}")

    # Khảo sát ngưỡng dup ACK
    n_seeds = 300
    table = sensitivity(n_seeds=n_seeds)
    print(f"\n=== Khảo sát ngưỡng dup ACK (p = {P_LOSS}, 100 RTT, TB {n_seeds} seed) ===")
    print(f"{'Ngưỡng':>7} {'Tahoe':>8} {'Reno':>8} {'% mất gói là dupACK (Reno)':>28}")
    for k, t, r, share in table:
        print(f"{k:>7} {t:>8.2f} {r:>8.2f} {share * 100:>27.1f}%")
    print("Đã lưu", plot_sensitivity(table, n_seeds))


if __name__ == "__main__":
    main()
