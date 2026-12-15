"""Map for the progress share: Bike Share stations sized by 2019-2025 trips, coloured by
downtown/suburb zone, over the former municipalities and the 2019 subway lines (EPSG:2952).

Run after build_zones.py:
  "C:\\Program Files\\ArcGIS\\Pro\\bin\\Python\\Scripts\\propy.bat" scripts\\figures\\zones_map.py
Writes figures/stations_by_zone_2019_2025.png
"""
from pathlib import Path
import arcpy
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

REPO = Path(__file__).resolve().parents[2]
GDB = REPO / "scripts/arcgis/GGR444_Group10.gdb"
SUBWAY = REPO / "data/raw/ttc_subway_shapefile_wgs84_2019/TTC_SUBWAY_LINES_WGS84.shp"
OUT = REPO / "figures/stations_by_zone_2019_2025.png"
OUT.parent.mkdir(exist_ok=True)
MTM10 = arcpy.SpatialReference(2952)
COL = {"Downtown": "#1B7F79", "Suburb": "#E07A2E"}
INK, MUTED, LAND = "#1D2B2A", "#6B7A78", "#F2F5F4"

fig, ax = plt.subplots(figsize=(8, 6.2), dpi=200)
fig.patch.set_facecolor("white")

with arcpy.da.SearchCursor(str(GDB / "former_municipalities"), ["SHAPE@", "AREA_NAME", "zone"]) as cur:
    for shp, name, zone in cur:
        for part in shp:
            xs = [p.X for p in part if p]
            ys = [p.Y for p in part if p]
            ax.fill(xs, ys, facecolor="#E3EFEE" if zone == "Downtown" else LAND,
                    edgecolor="#AEBBB9", linewidth=0.8, zorder=1)
        c = shp.labelPoint
        ax.text(c.X, c.Y, name.title(), ha="center", va="center", fontsize=8,
                color=MUTED, zorder=2, fontweight="bold")

with arcpy.da.SearchCursor(str(SUBWAY), ["SHAPE@"], spatial_reference=MTM10) as cur:
    for (shp,) in cur:
        for part in shp:
            ax.plot([p.X for p in part if p], [p.Y for p in part if p], color="#7D8A89",
                    linewidth=1.1, zorder=2, solid_capstyle="round")

pts = {"Downtown": ([], [], []), "Suburb": ([], [], [])}
with arcpy.da.SearchCursor(str(GDB / "bike_stations_zones"), ["SHAPE@XY", "zone", "trips_2019_2025"]) as cur:
    for (x, y), zone, trips in cur:
        pts[zone][0].append(x); pts[zone][1].append(y); pts[zone][2].append(trips or 0)
size = lambda t: 2 + (t / 1000) ** 0.75 * 0.9
for zone in ("Suburb", "Downtown"):
    xs, ys, ts = pts[zone]
    ax.scatter(xs, ys, s=[size(t) for t in ts], c=COL[zone], alpha=0.75, linewidths=0.2,
               edgecolors="white", zorder=3)

legend = [Line2D([], [], marker="o", ls="", color=COL["Downtown"], markersize=7,
                 label="Downtown (former City of Toronto)"),
          Line2D([], [], marker="o", ls="", color=COL["Suburb"], markersize=7, label="Suburb"),
          Line2D([], [], color="#7D8A89", lw=1.2, label="Subway / RT lines (2019)")]
for t in (10_000, 100_000, 300_000):
    legend.append(Line2D([], [], marker="o", ls="", color="#9AA5A4",
                         markersize=size(t) ** 0.5, label=f"{t:,} trips"))
ax.legend(handles=legend, loc="lower right", fontsize=8.5, frameon=False, labelcolor=INK,
          borderaxespad=0.2)

ax.set_aspect("equal")
ax.set_axis_off()
x0, x1 = ax.get_xlim(); y0, y1 = ax.get_ylim()
# scale bar, 5 km
bx, by = x0 + (x1 - x0) * 0.03, y0 + (y1 - y0) * 0.04
ax.plot([bx, bx + 5000], [by, by], color=INK, lw=2)
ax.text(bx + 2500, by + (y1 - y0) * 0.012, "5 km", ha="center", fontsize=7.5, color=INK)
ax.text(x0 + (x1 - x0) * 0.03, y1 - (y1 - y0) * 0.02, "N \u2191", fontsize=9, color=INK,
        fontweight="bold", va="top")
fig.text(0.01, 0.01, "Bike Share Toronto ridership 2019\u20132025; City of Toronto Open Data. "
         "NAD83(CSRS) MTM 10 (EPSG:2952).", fontsize=6.5, color=MUTED)
fig.tight_layout(pad=0.3)
fig.savefig(OUT, facecolor="white", bbox_inches="tight", pad_inches=0.05)
print("wrote", OUT)
