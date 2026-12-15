"""ArcGIS Generalized Linear Regression on the 2024 cross-section, for the residual map.
The Python model (scripts/regression.py) is the one we report; this
run shows we used GLR, and where the model under- or over-predicts.

Same variables as Model 2 (without year dummies), Continuous (Gaussian) on
log(trips per active day), 2024 station-years with short_year = 0.
Writes glr_2024 to GGR444_Group10.gdb and figures/glr_residuals_2024.png.

Run after build_factors.py and build_zones.py, with ArcGIS Pro closed:
  "C:\\Program Files\\ArcGIS\\Pro\\bin\\Python\\Scripts\\propy.bat" scripts\\arcgis\\run_glr_2024.py
"""
from pathlib import Path
import tempfile
import numpy as np
import pandas as pd
import arcpy
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
CLEAN = REPO / "data/clean"
GDB = HERE / "GGR444_Group10.gdb"
YEAR = 2024
arcpy.env.overwriteOutput = True

rates = pd.read_csv(CLEAN / "station_year_rates.csv")
df = (rates[(rates.year == YEAR) & (rates.short_year == 0)]
      .merge(pd.read_csv(CLEAN / "station_year_distances.csv"), on=["station_id", "year"])
      .merge(pd.read_csv(CLEAN / "bike_stations_census.csv")[
          ["station_id", "x_2952", "y_2952", "zone", "POP_DENS_KM2", "MED_HH_INC_2020"]], on="station_id")
      .merge(pd.read_csv(CLEAN / "station_factors.csv").drop(columns="zone"), on=["station_id", "year"]))
df = df.assign(
    log_tpad=df.log_trips_per_active_day,
    log_lane=np.log(df.dist_lane_m + 1), log_transit=np.log(df.dist_transit_m + 1),
    log_popdens=np.log(df.POP_DENS_KM2), log_income=np.log(df.MED_HH_INC_2020),
    suburb=(df.zone == "Suburb").astype(int), log_attr=np.log(df.n_attractions_500m + 1),
    log_green=np.log(df.dist_green_m + 1), n_st500=df.n_stations_500m)
X = ["log_lane", "log_transit", "log_popdens", "log_income", "suburb", "n_st500", "log_attr",
     "log_green", "pct_bicycle", "nia"]
cols = ["station_id", "x_2952", "y_2952", "zone", "log_tpad"] + X
assert df[cols].notna().all().all()
print(f"{YEAR}: {len(df)} stations")

with tempfile.TemporaryDirectory() as tmp:
    csv = Path(tmp) / "glr_input.csv"
    df[cols].to_csv(csv, index=False)
    pts = str(GDB / f"glr_input_{YEAR}")
    arcpy.management.XYTableToPoint(str(csv), pts, "x_2952", "y_2952",
                                    coordinate_system=arcpy.SpatialReference(2952))
out = str(GDB / f"glr_{YEAR}")
arcpy.stats.GeneralizedLinearRegression(pts, "log_tpad", "CONTINUOUS", out, X)
for m in arcpy.GetMessages(0).splitlines():
    if any(k in m for k in ("R-Squared", "AICc", "Jarque", "Koenker", "Wald", "Number of", "Variable", "log_",
                            "suburb", "n_st500", "pct_", "nia", "Intercept")):
        print("  ", m.rstrip())
arcpy.management.Delete(pts)

fields = [f.name for f in arcpy.ListFields(out)]
res_field = "STDRESID" if "STDRESID" in fields else "RESIDUAL"
print("residual field:", res_field)

# Moran's I on the residuals: clustered residuals mean a spatial factor is missing
mi = arcpy.stats.SpatialAutocorrelation(out, res_field, "NO_REPORT", "K_NEAREST_NEIGHBORS",
                                        "EUCLIDEAN_DISTANCE", "NONE", number_of_neighbors=8)
print(f"Moran's I on residuals: I = {float(mi[0]):.3f}, z = {float(mi[1]):.2f}, p = {float(mi[2]):.4f}")

# --- residual map ------------------------------------------------------------------------
pts_xy, res = [], []
with arcpy.da.SearchCursor(out, ["SHAPE@XY", res_field]) as cur:
    for xy, r in cur:
        pts_xy.append(xy); res.append(r)
pts_xy, res = np.array(pts_xy), np.array(res)
INK, MUTED = "#1D2B2A", "#6B7A78"
fig, ax = plt.subplots(figsize=(9, 5.2), dpi=200)
with arcpy.da.SearchCursor(str(GDB / "former_municipalities"), ["SHAPE@", "AREA_NAME", "zone"]) as cur:
    for shp, name, zone in cur:
        for part in shp:
            ax.fill([p.X for p in part if p], [p.Y for p in part if p],
                    facecolor="#EEF3F2" if zone == "Downtown" else "#F7F8F8",
                    edgecolor="#5E6B6A" if zone == "Downtown" else "#AEBBB9",
                    linewidth=1.3 if zone == "Downtown" else 0.8, zorder=1)
        c = shp.labelPoint
        if name != "TORONTO":
            ax.text(c.X, c.Y, name.title(), ha="center", va="center", fontsize=8, color=MUTED,
                    zorder=2, fontweight="bold", alpha=0.8)
bins = [-np.inf, -2.5, -1.5, -0.5, 0.5, 1.5, 2.5, np.inf]
colors = ["#2166AC", "#67A9CF", "#D1E5F0", "#E0E0E0", "#FDDBC7", "#EF8A62", "#B2182B"]
labels = ["< -2.5 (far fewer trips than predicted)", "-2.5 to -1.5", "-1.5 to -0.5", "-0.5 to 0.5",
          "0.5 to 1.5", "1.5 to 2.5", "> 2.5 (far more trips than predicted)"]
k = np.digitize(res, bins[1:-1])
order = np.argsort(np.abs(res))
ax.scatter(pts_xy[order, 0], pts_xy[order, 1], c=[colors[i] for i in k[order]], s=12,
           linewidths=0.25, edgecolors="#7A7A7A", zorder=3)
pad = 1500
ax.set_xlim(pts_xy[:, 0].min() - pad, pts_xy[:, 0].max() + pad)
ax.set_ylim(pts_xy[:, 1].min() - pad, pts_xy[:, 1].max() + pad)
ax.set_aspect("equal"); ax.set_axis_off()
leg = [Line2D([], [], marker="o", ls="", color=c, markeredgecolor="#7A7A7A", markersize=6,
              label=f"{l} ({(k == i).sum()})") for i, (c, l) in enumerate(zip(colors, labels))]
ax.legend(handles=leg, title="Standardized residual", title_fontsize=8, loc="upper left",
          bbox_to_anchor=(1.0, 1.0), fontsize=7.5, frameon=False, labelcolor=INK)
x0, x1 = ax.get_xlim(); y0, y1 = ax.get_ylim()
bx, by = x0 + (x1 - x0) * 0.03, y0 + (y1 - y0) * 0.04
ax.plot([bx, bx + 2000], [by, by], color=INK, lw=2)
ax.text(bx + 1000, by + (y1 - y0) * 0.015, "2 km", ha="center", fontsize=7.5, color=INK)
ax.text(x0 + (x1 - x0) * 0.03, y1 - (y1 - y0) * 0.02, "N \u2191", fontsize=9, color=INK,
        fontweight="bold", va="top")
ax.set_title(f"Where the model misses: GLR residuals, {YEAR}\n"
             f"{len(res)} stations, log(trips per active day) on access, census and x-factors",
             fontsize=10, color=INK, loc="left")
fig.text(0.01, 0.01, "Generalized Linear Regression (Continuous), ArcGIS Pro. Bike Share Toronto; "
         "City of Toronto Open Data; 2021 Census. EPSG:2952.", fontsize=6, color=MUTED)
fig.tight_layout(pad=0.4)
png = REPO / "figures" / f"glr_residuals_{YEAR}.png"
fig.savefig(png, facecolor="white", bbox_inches="tight", pad_inches=0.08)
print("wrote", png)
