"""T6 - Mô phỏng cwnd theo Tahoe và Reno (bản gọn). Chạy: python tcp_cwnd_gon.py"""
import matplotlib.pyplot as plt

ROUNDS = 20            # số RTT mô phỏng
SSTHRESH0 = 20         # ngưỡng ban đầu
LOSS = {7: "dup"}      # RTT -> loại mất gói: "dup" (3 dup ACK) hoặc "timeout"


def simulate(variant):
    cwnd, ssthresh, phase = 1, SSTHRESH0, "SS"
    rows = []
    for t in range(ROUNDS):
        rows.append((t, cwnd, ssthresh, phase))   # trạng thái ĐẦU RTT t
        if t in LOSS:                             # --- có mất gói ---
            ssthresh = max(cwnd // 2, 2)          # bước 1: ssthresh = cwnd/2
            if variant == "reno" and LOSS[t] == "dup":
                cwnd, phase = ssthresh, "CA"      # Reno + 3 dup ACK: fast recovery
            else:
                cwnd, phase = 1, "SS"             # Tahoe, hoặc Reno gặp timeout
        elif phase == "SS":                       # --- slow start ---
            cwnd = min(cwnd * 2, ssthresh)
            if cwnd == ssthresh:
                phase = "CA"
        else:                                     # --- congestion avoidance ---
            cwnd += 1
    return rows


tahoe, reno = simulate("tahoe"), simulate("reno")

print("RTT | Tahoe: cwnd ssthresh pha | Reno: cwnd ssthresh pha")
for a, b in zip(tahoe, reno):
    print(f"{a[0]:>3} |       {a[1]:>4} {a[2]:>7} {a[3]:>4} |       {b[1]:>4} {b[2]:>7} {b[3]:>4}"
          + ("   <- mất gói" if a[0] in LOSS else ""))

x = [r[0] for r in tahoe]
plt.plot(x, [r[1] for r in tahoe], "o-", label="Tahoe cwnd")
plt.plot(x, [r[1] for r in reno], "s--", label="Reno cwnd")
plt.step(x, [r[2] for r in tahoe], "--", where="post", color="gray", label="ssthresh")
for t in LOSS:
    plt.axvline(t, color="red", ls=":")
plt.xticks(x)
plt.xlabel("RTT")
plt.ylabel("MSS")
plt.title("cwnd của Tahoe và Reno")
plt.legend()
plt.grid(alpha=0.4)
plt.savefig("cwnd_gon.png", dpi=150)
plt.show()
