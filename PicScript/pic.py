import matplotlib.pyplot as plt
import matplotlib as mpl
import numpy as np
from matplotlib.patches import FancyArrowPatch

mpl.rcParams.update({
    "font.size": 11, "font.family": "serif", "axes.linewidth": 0.8,
    "savefig.dpi": 300, "savefig.bbox": "tight",
    "pdf.fonttype": 42, "ps.fonttype": 42,
})


methods = {
    "SmartCommit":     (0.545, 0.333),
    "Flexeme":         (0.493, 0.443),
    "UTango":          (0.473, 0.353),
    "SPatch":          (0.393, 0.313),
    "Atomizer":        (0.403, 0.305),
    "DisPatch":        (0.408, 0.293),
    "LLM (zero-shot)": (0.373, 0.265),
    "LLM (few-shot)":  (0.333, 0.263),
    "NEST":            (0.150, 0.160),
}
palette = {
    "SmartCommit":"#7B8FC4","Flexeme":"#F08050","UTango":"#4FB89A",
    "SPatch":"#E07AB8","Atomizer":"#9BCF4A","DisPatch":"#F0C419",
    "LLM (zero-shot)":"#9A9A9A","LLM (few-shot)":"#D9B384","NEST":"#1F2D5C",
}

fig, ax = plt.subplots(figsize=(5.2, 4.0))


ax.set_facecolor("#F7F8FA")                      
ax.axspan = ax.add_patch(plt.Rectangle((0.30, 0.22), 0.30, 0.30,
              facecolor="#F3D9C7", alpha=0.35, zorder=0, edgecolor="none"))

ax.add_patch(plt.Rectangle((0.05, 0.05), 0.18, 0.18,
              facecolor="#CFE8D6", alpha=0.45, zorder=0, edgecolor="none"))





for name,(bpr,fpr) in methods.items():
    if name=="NEST":
        ax.scatter(bpr,fpr,marker="*",s=380,color=palette[name],
                   edgecolors="white",linewidths=1.2,zorder=6)
    else:
        ax.scatter(bpr,fpr,marker="o",s=110,color=palette[name],
                   edgecolors="white",linewidths=1.0,zorder=5)


offset={
    "SmartCommit":(0,0.016,"center","bottom"),
    "Flexeme":(0.012,0,"left","center"),
    "UTango":(-0.012,0.009,"right","bottom"),
    "SPatch":(-0.011,-0.004,"right","top"),
    "Atomizer":(0.013,0.004,"left","bottom"),
    "DisPatch":(0.011,-0.013,"left","top"),
    "LLM (zero-shot)":(0,-0.036,"center","top"),
    "LLM (few-shot)":(-0.016,-0.016,"center","top"),
    "NEST":(0.018,0,"left","center"),
}
for name,(bpr,fpr) in methods.items():
    dx,dy,ha,va=offset[name]
    fw="bold" if name=="NEST" else "normal"
    fs=10.5 if name=="NEST" else 9
    col=palette["NEST"] if name=="NEST" else "0.15"
    ax.text(bpr+dx,fpr+dy,name,fontsize=fs,fontweight=fw,ha=ha,va=va,
            zorder=7,color=col)

ax.set_xlabel("Bloated-patch rate (BPR)")
ax.set_ylabel("Fragmented-patch rate (FPR)")
ax.set_xlim(0.05,0.60)
ax.set_ylim(0.05,0.52)
ax.set_xticks(np.arange(0.1,0.61,0.1))
ax.set_yticks(np.arange(0.1,0.51,0.1))
ax.grid(True,color="white",lw=1.0,zorder=0)        
ax.set_axisbelow(True)
for s in ("top","right"): ax.spines[s].set_visible(False)

fig.tight_layout()
fig.savefig("rq2_bpr_fpr.pdf")
fig.savefig("rq2_bpr_fpr.png")
plt.show()