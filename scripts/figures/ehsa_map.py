"""Emerging Hot Spot maps.

Run after scripts/arcgis/run_hotspots.py:
  "C:\\Program Files\\ArcGIS\\Pro\\bin\\Python\\Scripts\\propy.bat" scripts\\figures\\ehsa_map.py
Writes figures/ehsa_full_2019_2025.png and figures/ehsa_2023_2025.png
"""
from pathlib import Path
import arcpy
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

REPO = Path(__file__).resolve().parents[2]
GDB = REPO / "scripts/arcgis/GGR444_Group10.gdb"
INK, MUTED = "#1D2B2A", "#6B7A78"

# Esri-style EHSA colours: hot spots in reds, cold spots in blues, darker = more consistent
COL = {
    "Persistent Hot Spot": "#99000D", "Intensifying Hot Spot": "#D7301F",
    "Consecutive Hot Spot": "#EF6548", "New Hot Spot": "#FC8D59",
    "Diminishing Hot Spot": "#FDBB84", "Sporadic Hot Spot": "#F4A6A6",
    "Oscillating Hot Spot": "#E7B9C4", "Historical Hot Spot": "#D9C3A6",
    "Persistent Cold Spot": "#08306B", "Intensifying Cold Spot": "#2171B5",
    "Consecutive Cold Spot": "#4292C6", "New Cold Spot": "#6BAED6",
    "Diminishing Cold Spot": "#9ECAE1", "Sporadic Cold Spot": "#A6BDDB",
    "Oscillating Cold Spot": "#B9C4E7", "Historical Cold Spot": "#B8C7CC",
    "No Pattern Detected": "#D4D9D8",
}
MAPS = [("ehsa_full_2019_2025", "324 stations open all of 2019\u20132025, monthly trips per active day"),
        ("ehsa_2023_2025", "618 stations, 2023\u20132025, monthly trips per active day")]


def draw(layer, subtitle):
    pts = {}
    with arcpy.da.SearchCursor(str(GDB / layer), ["SHAPE@XY", "PATTERN"]) as cur:
        for (x, y), pat in cur:
            pts.setdefault(pat, ([], []))
            pts[pat][0].append(x); pts[pat][1].append(y)
    xs = [x for p in pts.values() for x in p[0]]
    ys = [y for p in pts.values() for y in p[1]]
    pad = 1500
    ext = (min(xs) - pad, max(xs) + pad, min(ys) - pad, max(ys) + pad)

    fig, ax = plt.subplots(figsize=(9, 5.2), dpi=200)
    with arcpy.da.SearchCursor(str(GDB / "former_municipalities"), ["SHAPE@", "AREA_NAME", "zone"]) as cur:
        for shp, name, zone in cur:
            for part in shp:
                ax.fill([p.X for p in part if p], [p.Y for p in part if p],
                        facecolor="#EEF3F2" if zone == "Downtown" else "#F7F8F8",
                        edgecolor="#5E6B6A" if zone == "Downtown" else "#AEBBB9",
                        linewidth=1.3 if zone == "Downtown" else 0.8, zorder=1)
            c = shp.labelPoint
            # the TORONTO label would sit under the hot spots; the outline marks it instead
            if name != "TORONTO" and ext[0] < c.X < ext[1] and ext[2] < c.Y < ext[3]:
                ax.text(c.X, c.Y, name.title(), ha="center", va="center", fontsize=8,
                        color=MUTED, zorder=2, fontweight="bold", alpha=0.8)

    # no pattern first, then cold, then hot on top
    order = sorted(pts, key=lambda p: (p != "No Pattern Detected", "Hot" in p, list(COL).index(p) * -1))
    for pat in order:
        px, py = pts[pat]
        ax.scatter(px, py, s=9 if pat == "No Pattern Detected" else 16, c=COL.get(pat, "#888"),
                   linewidths=0.25, edgecolors="white", zorder=3)

    ax.set_xlim(ext[0], ext[1]); ax.set_ylim(ext[2], ext[3])
    ax.set_aspect("equal"); ax.set_axis_off()
    legend = [Line2D([], [], marker="o", ls="", color=COL[p], markersize=6,
                     label=f"{p} ({len(pts[p][0])})") for p in COL if p in pts]
    legend.append(Line2D([], [], color="#5E6B6A", lw=1.3, label="Downtown (former City of Toronto)"))
    ax.legend(handles=legend, loc="upper left", bbox_to_anchor=(1.0, 1.0), fontsize=7.5,
              frameon=False, labelcolor=INK)
    x0, x1, y0, y1 = ext
    bx, by = x0 + (x1 - x0) * 0.03, y0 + (y1 - y0) * 0.04
    ax.plot([bx, bx + 2000], [by, by], color=INK, lw=2)
    ax.text(bx + 1000, by + (y1 - y0) * 0.015, "2 km", ha="center", fontsize=7.5, color=INK)
    ax.text(x0 + (x1 - x0) * 0.03, y1 - (y1 - y0) * 0.02, "N \u2191", fontsize=9, color=INK,
            fontweight="bold", va="top")
    ax.set_title(f"Emerging hot spots of Bike Share use\n{subtitle}", fontsize=10, color=INK,
                 loc="left")
    fig.text(0.01, 0.01, "Emerging Hot Spot Analysis (Getis-Ord Gi*, 8 nearest neighbours, each month "
             "compared with the same month citywide). Bike Share Toronto; City of Toronto Open Data. "
             "EPSG:2952.", fontsize=6, color=MUTED)
    fig.tight_layout(pad=0.4)
    out = REPO / "figures" / f"{layer}.png"
    fig.savefig(out, facecolor="white", bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)
    print("wrote", out)


for layer, subtitle in MAPS:
    draw(layer, subtitle)
