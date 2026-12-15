"""Bike lane before/after (difference-in-differences) for Bloor St W, University Ave and Yonge St.

Usage: python bike_lane_before_after.py <corridor_shp_dir> <all_lanes_shp> <clean_dir> <out_dir>

Method :
  - An "event" is one corridor's segments installed in one year Y (the INSTALLED field).
    Only segments installed 2020-2024 qualify: they need a full year of data before (Y-1)
    and after (Y+1). The install month is not recorded, so year Y itself is skipped.
  - Treated stations: within 300 m of the event's segments.
    Comparison stations: 300 m to 1 km away.
  - Both groups exclude stations within 300 m of any other lane installed in Y-1 to Y+1
    (from the all-routes layer), so another new lane can't drive the change.
  - Stations must be in service for all of Y-1 and Y+1 (first trip by the end of January Y-1,
    last trip in December Y+1 or later).
  - Measure: mean monthly trips (starts) in Y-1 and Y+1. Using whole calendar years
    matches the months, so season cancels out.
  - Effect = (after - before)_treated - (after - before)_comparison, in trips per month,
    and the same in % growth.
"""
import sys
from pathlib import Path
import pandas as pd
import shapefile
from shapely.geometry import shape, Point
from shapely.ops import unary_union

TREAT_M, COMP_M = 300, 1000
corr_dir, all_shp, clean, out = (Path(a) for a in sys.argv[1:5])
out.mkdir(parents=True, exist_ok=True)

def read(path):
    r = shapefile.Reader(str(path))
    return [(rec.as_dict(), shape(s.__geo_interface__)) for rec, s in zip(r.records(), r.shapes())]

segs = []
for f, name in [("Blooe_bike_lanes_2025.shp", "Bloor St W"), ("Uni_bike_lanes_2025.shp", "University Ave"),
                ("Yonge_bike_lanes_2025.shp", "Yonge St")]:
    segs += [dict(corridor=name, geom=g, **{k: rec[k] for k in ("SEG_ID", "INSTALLED", "FROM_ST", "TO_ST")})
             for rec, g in read(corr_dir / f)]
segs = pd.DataFrame(segs)
others = pd.DataFrame([dict(SEG_ID=rec["SEG_ID"], INSTALLED=rec["INSTALLED"], geom=g) for rec, g in read(all_shp)])

st = pd.read_csv(clean / "stations_2952.csv", parse_dates=["first_trip", "last_trip"])
st["pt"] = [Point(x, y) for x, y in zip(st["x_2952"], st["y_2952"])]
sm = pd.read_csv(clean / "station_month_2019_2025.csv", parse_dates=["month"])
sm["year"] = sm["month"].dt.year
# mean monthly trips per station-year, counting months with no record as 0
yearly = sm.groupby(["station_id", "year"])["trips_start"].sum().div(12).rename("mean_monthly")

events, members = [], []
for (corr, y), grp in segs[segs["INSTALLED"].between(2020, 2024)].groupby(["corridor", "INSTALLED"]):
    lane = unary_union(list(grp["geom"]))
    window = others[others["INSTALLED"].between(y - 1, y + 1) & ~others["SEG_ID"].isin(grp["SEG_ID"])]
    other_new = unary_union(list(window["geom"])) if len(window) else None
    s = st[(st["first_trip"] <= f"{y-1}-01-31") & (st["last_trip"] >= f"{y+1}-12-01")].copy()
    s["dist_m"] = [lane.distance(p) for p in s["pt"]]
    s["near_other_new"] = [other_new is not None and other_new.distance(p) <= TREAT_M for p in s["pt"]]
    s["group"] = pd.cut(s["dist_m"], [-1, TREAT_M, COMP_M], labels=["treated", "comparison"])
    n_excl = (s["group"].notna() & s["near_other_new"]).sum()
    s = s[s["group"].notna() & ~s["near_other_new"]]
    s["before"] = [yearly.get((i, y - 1), 0.0) for i in s["station_id"]]
    s["after"] = [yearly.get((i, y + 1), 0.0) for i in s["station_id"]]
    s["corridor"], s["install_year"] = corr, y
    members.append(s[["corridor", "install_year", "station_id", "group", "dist_m", "before", "after"]])
    g = s.groupby("group", observed=True)[["before", "after"]].mean()
    n = s["group"].value_counts()
    row = dict(corridor=corr, install_year=y, segments=" / ".join(grp["FROM_ST"] + " to " + grp["TO_ST"]),
               before_year=y - 1, after_year=y + 1,
               n_treated=int(n.get("treated", 0)), n_comparison=int(n.get("comparison", 0)),
               other_new_segments_in_window=int(len(window)),
               excluded_stations_near_them=int(n_excl))
    if {"treated", "comparison"} <= set(g.index):
        t, c = g.loc["treated"], g.loc["comparison"]
        row.update(treated_before=t.before, treated_after=t.after, comparison_before=c.before,
                   comparison_after=c.after,
                   did_trips_per_month=(t.after - t.before) - (c.after - c.before),
                   treated_growth_pct=100 * (t.after / t.before - 1),
                   comparison_growth_pct=100 * (c.after / c.before - 1))
        row["did_growth_pct_points"] = row["treated_growth_pct"] - row["comparison_growth_pct"]
    events.append(row)

ev = pd.DataFrame(events).round(1)
ev.to_csv(out / "bike_lane_before_after.csv", index=False)
pd.concat(members).round(1).to_csv(out / "bike_lane_before_after_stations.csv", index=False)
pd.set_option("display.width", 250)
print(ev.drop(columns=["segments"]).to_string(index=False))
