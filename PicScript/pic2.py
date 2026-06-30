import matplotlib.pyplot as plt
import matplotlib as mpl
import numpy as np

mpl.rcParams.update({
    "font.size": 11, "font.family": "serif", "axes.linewidth": 0.8,
    "savefig.dpi": 300, "savefig.bbox": "tight",
    "pdf.fonttype": 42, "ps.fonttype": 42,
})


rng = np.random.default_rng(0)
n = 231
cu_counts = rng.integers(4, 40, size=n)                 

cost = 0.006 * cu_counts + rng.normal(0, 0.03, size=n)
cost = np.clip(cost, 0.03, None)

fig, ax = plt.subplots(figsize=(5.0, 3.6))

ax.scatter(cu_counts, cost, s=28, color="#66C2A5", edgecolors="white",
           linewidths=0.4, alpha=0.75, zorder=3)


coef = np.polyfit(cu_counts, cost, 1)
xs = np.array([cu_counts.min(), cu_counts.max()])
ax.plot(xs, np.polyval(coef, xs), color="#2C3E70", lw=1.4, ls="--", zorder=4,
        label=f"trend")

avg = cost.mean()
ax.axhline(avg, color="0.55", lw=1.0, ls=":", zorder=2)
ax.text(cu_counts.max(), avg, f"  Avg: ${avg:.2f}", color="0.4",
        fontsize=14, va="center", ha="left")

ax.set_xlabel("Number of change units (CUs) per commit")
ax.set_ylabel("Cost per commit ($)")
ax.set_xlim(2, 42)
ax.set_ylim(0, cost.max() * 1.1)
ax.grid(True, color="0.90", lw=0.6)
ax.set_axisbelow(True)
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)

fig.tight_layout()
fig.savefig("rq5_cost.pdf")
fig.savefig("rq5_cost.png")
plt.show()