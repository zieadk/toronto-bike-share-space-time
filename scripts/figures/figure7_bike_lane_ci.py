"""Figure 7 of the report: bike lane effects with 95% confidence intervals (print version).

Same chart as section 4 of scripts/figures/review_figures.py, sized for a 6.5 in page width, with the title
and method note left to the report caption.
Usage: python figure7_bike_lane_ci.py <folder with bike_lane_did_events.csv and _pooled.csv> <output png>
"""
import sys
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

CLEAN, OUT = Path(sys.argv[1]), Path(sys.argv[2])
MUTED, GRID, SURF = "#52514e", "#e4e3df", "#ffffff"
BLUE, ORANGE = "#2a78d6", "#eb6834"
plt.rcParams.update({"font.family": "DejaVu Sans", "axes.edgecolor": GRID, "axes.labelcolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": MUTED})

ev = pd.read_csv(CLEAN / "bike_lane_did_events.csv").query("measure == 'trips per active day'")
po = pd.read_csv(CLEAN / "bike_lane_did_pooled.csv").query("measure == 'trips per active day'")
RC = {"300m-1km": BLUE, "1-3km": ORANGE}
RING_LABEL = {"300m-1km": "300 m–1 km away (main)", "1-3km": "1–3 km away (spillover check)"}
events = list(dict.fromkeys(ev.event))
rows = events + ["Pooled, all 7", "Pooled, 2022+ only"]

fig, ax = plt.subplots(figsize=(6.5, 4.4), dpi=300, facecolor=SURF)
for j, (ring, c) in enumerate(RC.items()):
    off = -0.16 if j == 0 else 0.16
    e = ev[ev.ring == ring].set_index("event")
    p = po[po.ring == ring].set_index("events")
    vals = [e.loc[k] for k in events] + [p.loc["all 7 events"], p.loc["installed 2022+ (after COVID)"]]
    for i, r in enumerate(vals):
        y = i + off
        ax.plot([r.ci_low_pct, r.ci_high_pct], [y, y], color=c, lw=1.8, solid_capstyle="round")
        ax.scatter(r.effect_pct, y, s=26 if i < len(events) else 46, color=c, edgecolors=SURF, linewidths=1,
                   zorder=3, marker="o" if i < len(events) else "D")
ax.axvline(0, color=MUTED, lw=1)
ax.axhline(len(events) - 0.5, color=GRID, lw=1)
ntr = ev[ev.ring == "300m-1km"].set_index("event").n_treated
ax.set_yticks(range(len(rows)), [f"{k}  (n = {int(ntr[k])})" if k in ntr else k for k in rows], fontsize=9)
ax.invert_yaxis()
ax.set_xlabel("Change in trips per active day within 300 m of the new lane,\nrelative to comparison stations (%)",
              fontsize=9)
ax.grid(axis="x", color=GRID, lw=0.6)
ax.set_axisbelow(True)
for s in ("top", "right", "left"):
    ax.spines[s].set_visible(False)
ax.tick_params(labelsize=9)
ax.legend(handles=[Line2D([], [], color=RC[r], lw=2, marker="o", label=f"Comparison stations {RING_LABEL[r]}")
                   for r in RC], loc="upper center", bbox_to_anchor=(0.4, -0.2), ncol=1, fontsize=8.5,
          frameon=False)
fig.tight_layout()
fig.savefig(OUT, facecolor=SURF, bbox_inches="tight", pad_inches=0.06)
print(OUT)
