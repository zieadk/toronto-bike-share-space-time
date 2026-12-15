"""Figures for the reviewed step 8 (labels, hourly clusters) and the bike lane test.

Run after explain_labels_clusters.py and bike_lane_did.py:
  "C:\\Program Files\\ArcGIS\\Pro\\bin\\Python\\Scripts\\propy.bat" scripts\\figures\\review_figures.py
Writes:
  figures/hour_clusters_map_profile.png   cluster map + the three daily rhythms
  figures/station_labels_map.png          commuter / mixed / leisure, city + downtown zoom
  figures/label_factors.png               why: local factors by station label
  figures/bike_lane_effects_ci.png        per-event and pooled effects with 95% CIs
"""
from pathlib import Path
import arcpy
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle

REPO = Path(__file__).resolve().parents[2]
CLEAN, MAPS = REPO / "data/clean", REPO / "figures"
GDB = REPO / "scripts/arcgis/GGR444_Group10.gdb"
SUBWAY = REPO / "data/raw/ttc_subway_shapefile_wgs84_2019/TTC_SUBWAY_LINES_WGS84.shp"
MTM10 = arcpy.SpatialReference(2952)
INK, MUTED, GRID, SURF = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
BLUE, ORANGE, AQUA, GRAY = "#2a78d6", "#eb6834", "#1baf7a", "#9a9893"
CL_COL = {"8 am peak": BLUE, "5 pm peak": ORANGE, "Evening": AQUA}
LB_COL = {"commuter": BLUE, "mixed": GRAY, "leisure": AQUA}
SOURCE = "Bike Share Toronto ridership 2019\u20132025; City of Toronto Open Data. EPSG:2952."
plt.rcParams.update({"font.family": "DejaVu Sans", "axes.edgecolor": GRID, "axes.labelcolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.titlecolor": INK})

# ---- base layers, read once ----
munis = []
with arcpy.da.SearchCursor(str(GDB / "former_municipalities"), ["SHAPE@", "AREA_NAME", "zone"]) as cur:
    for shp, name, zone in cur:
        parts = [([p.X for p in part if p], [p.Y for p in part if p]) for part in shp]
        munis.append((parts, name, zone, shp.labelPoint))
subway = []
with arcpy.da.SearchCursor(str(SUBWAY), ["SHAPE@"], spatial_reference=MTM10) as cur:
    for (shp,) in cur:
        subway += [([p.X for p in part if p], [p.Y for p in part if p]) for part in shp]
st = pd.read_csv(CLEAN / "stations_2952.csv")[["station_id", "x_2952", "y_2952"]]


def basemap(ax, labels=True):
    for parts, name, zone, lp in munis:
        for xs, ys in parts:
            ax.fill(xs, ys, facecolor="#eef3f2" if zone == "Downtown" else "#f6f6f4",
                    edgecolor="#b9c3c1", linewidth=0.7, zorder=1)
        if labels:
            ax.text(lp.X, lp.Y, name.title(), ha="center", va="center", fontsize=7, color="#8b9593",
                    fontweight="bold", zorder=2)
    for xs, ys in subway:
        ax.plot(xs, ys, color="#8f9998", lw=0.9, zorder=2)
    ax.set_aspect("equal")
    ax.set_axis_off()


def scalebar(ax, km=5):
    x0, x1 = ax.get_xlim(); y0, y1 = ax.get_ylim()
    bx, by = x0 + (x1 - x0) * 0.03, y0 + (y1 - y0) * 0.04
    ax.plot([bx, bx + km * 1000], [by, by], color=INK, lw=2)
    ax.text(bx + km * 500, by + (y1 - y0) * 0.015, f"{km} km", ha="center", fontsize=7, color=INK)
    ax.text(bx, y1 - (y1 - y0) * 0.03, "N \u2191", fontsize=9, color=INK, fontweight="bold", va="top")


def dots(ax, df, col, colors, order, s=9):
    for k in order:
        d = df[df[col] == k]
        ax.scatter(d.x_2952, d.y_2952, s=s, c=colors[k], edgecolors=SURF, linewidths=0.35, zorder=3)


# ---- 1. hour clusters: map + profiles ----
cl = pd.read_csv(CLEAN / "station_hour_clusters.csv").merge(st, on="station_id")
prof = pd.read_csv(CLEAN / "tsc_hour_profile.csv").merge(cl[["station_id", "cluster_name"]], on="station_id")
mean = prof.groupby(["cluster_name", "hour"]).share.mean().unstack(0) * 100
order = ["8 am peak", "5 pm peak", "Evening"]
n = cl.cluster_name.value_counts()

fig = plt.figure(figsize=(12, 5.6), dpi=200, facecolor=SURF)
ax = fig.add_axes([0.0, 0.04, 0.58, 0.86])
basemap(ax)
dots(ax, cl, "cluster_name", CL_COL, ["8 am peak", "5 pm peak", "Evening"], s=8)
ax.set_xlim(cl.x_2952.min() - 1500, cl.x_2952.max() + 1500)
ax.set_ylim(cl.y_2952.min() - 1500, cl.y_2952.max() + 1500)
scalebar(ax)
ax.legend(handles=[Line2D([], [], marker="o", ls="", color=CL_COL[k], markersize=7, label=f"{k} ({n[k]} stations)")
                   for k in order], loc="lower right", fontsize=8, frameon=False, labelcolor=INK)
bx = fig.add_axes([0.64, 0.17, 0.34, 0.66], facecolor=SURF)
for k in order:
    bx.plot(mean.index, mean[k], color=CL_COL[k], lw=2, solid_capstyle="round")
    pk = mean[k].idxmax()
    bx.annotate(f"{k}", (pk, mean[k].max()), xytext=(0, 6), textcoords="offset points",
                ha="center", fontsize=8.5, color=INK)
bx.set_xticks([0, 6, 12, 18, 23], ["12 am", "6 am", "noon", "6 pm", "11 pm"])
bx.set_ylabel("Share of weekday departures (%)", fontsize=8.5)
bx.grid(axis="y", color=GRID, lw=0.6); bx.set_axisbelow(True)
for s in ("top", "right"):
    bx.spines[s].set_visible(False)
bx.tick_params(labelsize=8)
bx.set_title("Average weekday departures by hour", fontsize=9.5, loc="left")
fig.text(0.01, 0.95, "Three daily rhythms: morning departures from homes, 5 pm departures from workplaces, "
         "and evening rides by parks and the waterfront", fontsize=11, color=INK, fontweight="bold")
fig.text(0.01, 0.01, "Time Series Clustering (profile, correlation), k = 3, 876 stations with 1,000+ trips, weekday "
         "departures pooled 2019\u20132025. " + SOURCE, fontsize=6.5, color=MUTED)
fig.savefig(MAPS / "hour_clusters_map_profile.png", facecolor=SURF, bbox_inches="tight", pad_inches=0.08)
plt.close(fig)

# ---- 2. station labels: city + downtown zoom ----
lb = pd.read_csv(CLEAN / "station_labels.csv")
lorder = ["commuter", "mixed", "leisure"]
fig = plt.figure(figsize=(12, 5.4), dpi=200, facecolor=SURF)
a1 = fig.add_axes([0.0, 0.05, 0.56, 0.85]); a2 = fig.add_axes([0.58, 0.05, 0.41, 0.85])
for a in (a1, a2):
    basemap(a, labels=(a is a1))
    dots(a, lb, "label", LB_COL, ["mixed", "commuter", "leisure"], s=9 if a is a1 else 16)
a1.set_xlim(lb.x_2952.min() - 1500, lb.x_2952.max() + 1500)
a1.set_ylim(lb.y_2952.min() - 1500, lb.y_2952.max() + 1500)
zx, zy = (308500, 318500), (4831500, 4838500)
a2.set_xlim(*zx); a2.set_ylim(*zy)
a1.add_patch(Rectangle((zx[0], zy[0]), zx[1] - zx[0], zy[1] - zy[0], fill=False, ec=INK, lw=0.8, zorder=4))
scalebar(a1); scalebar(a2, km=1)
a2.set_title("Downtown core (box on the left map)", fontsize=9, color=MUTED, loc="left")
cnt = lb.label.value_counts()
a1.legend(handles=[Line2D([], [], marker="o", ls="", color=LB_COL[k], markersize=7,
                          label=f"{k.title()} ({cnt[k]})") for k in lorder],
          loc="upper right", fontsize=8, frameon=False, labelcolor=INK, title="Most common label, 2019\u20132025",
          title_fontsize=8)
fig.text(0.01, 0.95, "Commuter stations sit in the dense core; leisure stations line the waterfront, parks "
         "and the suburbs", fontsize=11, color=INK, fontweight="bold")
fig.text(0.01, 0.0, "Each station-year (100+ trips) is compared with that year's citywide medians of rush-hour "
         "share and weekend share; a station gets its most common label. " + SOURCE, fontsize=6.5, color=MUTED)
fig.savefig(MAPS / "station_labels_map.png", facecolor=SURF, bbox_inches="tight", pad_inches=0.08)
plt.close(fig)

# ---- 3. why: factors by label ----
pf = pd.read_csv(CLEAN / "cluster_label_factor_profile.csv").query("grouping == 'label'").set_index("group").loc[lorder]
panels = [("n_stations_500m", "Other stations\nwithin 500 m", "{:.1f}", 1),
          ("dist_transit_m", "Distance to subway/LRT\n(km)", "{:.1f}", 0.001),
          ("dist_green_m", "Distance to a park\n(m)", "{:.0f}", 1),
          ("casual_share", "Casual riders,\n2024\u201325 (%)", "{:.0f}", 100),
          ("summer_share", "Trips in June\u2013Sept\n(%)", "{:.0f}", 100),
          ("nia", "In a Neighbourhood\nImprovement Area (%)", "{:.0f}", 100)]
fig, axs = plt.subplots(1, len(panels), figsize=(12, 3.6), dpi=200, facecolor=SURF)
for ax, (col, title, fmt, k) in zip(axs, panels):
    v = pf[col] * k
    ax.bar(range(3), v, color=[LB_COL[c] for c in lorder], width=0.68, edgecolor=SURF, linewidth=2)
    for i, x in enumerate(v):
        ax.text(i, x, fmt.format(x), ha="center", va="bottom", fontsize=8.5, color=INK)
    ax.set_xticks(range(3), [c.title() for c in lorder], fontsize=8)
    ax.set_title(title, fontsize=8.5, loc="left")
    ax.set_yticks([]); ax.set_facecolor(SURF)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.set_ylim(0, v.max() * 1.18)
fig.suptitle("Leisure stations are isolated, far from transit, next to parks and used by casual riders in summer",
             x=0.01, ha="left", fontsize=11, color=INK, fontweight="bold")
fig.text(0.01, -0.04, "Medians per station (NIA: share of stations). Station label = most common label over its years. "
         "Census 2021; City of Toronto Open Data; Bike Share Toronto ridership.", fontsize=6.5, color=MUTED)
fig.tight_layout(rect=(0, 0, 1, 0.92))
fig.savefig(MAPS / "label_factors.png", facecolor=SURF, bbox_inches="tight", pad_inches=0.08)
plt.close(fig)

# ---- 4. bike lanes: effects with CIs ----
ev = pd.read_csv(CLEAN / "bike_lane_did_events.csv").query("measure == 'trips per active day'")
po = pd.read_csv(CLEAN / "bike_lane_did_pooled.csv").query("measure == 'trips per active day'")
RC = {"300m-1km": BLUE, "1-3km": ORANGE}
RING_LABEL = {"300m-1km": "300 m–1 km away (main)", "1-3km": "1–3 km away (spillover check)"}
events = list(dict.fromkeys(ev.event))
rows = events + ["Pooled, all 7", "Pooled, 2022+ only"]
fig, ax = plt.subplots(figsize=(9, 5.2), dpi=200, facecolor=SURF)
for j, (ring, c) in enumerate(RC.items()):
    off = -0.16 if j == 0 else 0.16
    e = ev[ev.ring == ring].set_index("event")
    p = po[po.ring == ring].set_index("events")
    vals = [e.loc[k] for k in events] + [p.loc["all 7 events"], p.loc["installed 2022+ (after COVID)"]]
    for i, r in enumerate(vals):
        y = i + off
        ax.plot([r.ci_low_pct, r.ci_high_pct], [y, y], color=c, lw=2, solid_capstyle="round")
        ax.scatter(r.effect_pct, y, s=34 if i < len(events) else 60, color=c, edgecolors=SURF, linewidths=1.2,
                   zorder=3, marker="o" if i < len(events) else "D")
ax.axvline(0, color=MUTED, lw=1)
ax.axhline(len(events) - 0.5, color=GRID, lw=1)
ntr = ev[ev.ring == "300m-1km"].set_index("event").n_treated
ax.set_yticks(range(len(rows)), [f"{k}  (n={int(ntr[k])})" if k in ntr else k for k in rows], fontsize=8.5)
ax.invert_yaxis()
ax.set_xlabel("Change in trips per active day at stations within 300 m, relative to comparison stations (%)",
              fontsize=8.5)
ax.grid(axis="x", color=GRID, lw=0.6); ax.set_axisbelow(True)
for s in ("top", "right", "left"):
    ax.spines[s].set_visible(False)
ax.tick_params(labelsize=8.5)
ax.legend(handles=[Line2D([], [], color=RC[r], lw=2, marker="o", label=f"Comparison stations {RING_LABEL[r]}")
                   for r in RC], loc="upper center", bbox_to_anchor=(0.45, -0.1), ncol=2, fontsize=8, frameon=False)
ax.set_title("No consistent jump in use next to new bike lanes: most 95% intervals cross zero",
             fontsize=11, loc="left", fontweight="bold")
fig.text(0.01, -0.07, "Station-level log change, year before to year after install (install year skipped); "
         "stations near other new lanes excluded. Pooled: event dummies, SE clustered by station. "
         "n = treated stations.", fontsize=6.5, color=MUTED)
fig.tight_layout()
fig.savefig(MAPS / "bike_lane_effects_ci.png", facecolor=SURF, bbox_inches="tight", pad_inches=0.08)
plt.close(fig)
print("wrote 4 figures to", MAPS)
