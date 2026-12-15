"""Bike lane before/after, checked and extended (extends bike_lane_before_after.py).

Same events and rules as bike_lane_before_after.py (corridor segments grouped by install year Y, 2020-2024;
year before Y-1 vs year after Y+1; stations open all of both years; stations within 300 m of any
OTHER lane installed in Y-1..Y+1 dropped). What this adds:

1. Reproduces that script's group-mean numbers, as a check.
2. Station-level effect with uncertainty. Outcome = log(after / before) per station, so a big
   downtown station does not swamp the group mean. Effect per event = mean log change of treated
   minus comparison, with a 95% CI. Pooled effect = OLS of log change on treated + event dummies,
   standard errors clustered by station (a station can be in several events).
3. Two robustness checks:
   - comparison ring 1-3 km instead of 300 m-1 km. Riders from 300 m-1 km away can also use the new
     lane, which would pull the difference toward zero.
   - trips per active day (the regression's measure) instead of mean monthly trips.

Inputs: data/clean/bike_lane_corridors/ (corridor shapefiles), data/clean/bike_lanes_2952/
(full City cycling network, INSTALLED year), stations_2952.csv, station_month_2019_2025.csv.
Outputs: data/clean/bike_lane_did_events.csv, data/clean/bike_lane_did_pooled.csv
Run:  "C:\\Program Files\\ArcGIS\\Pro\\bin\\Python\\Scripts\\propy.bat" scripts\\bike_lane_did.py
"""
from pathlib import Path
import numpy as np
import pandas as pd
import arcpy
from scipy.stats import norm

REPO = Path(__file__).resolve().parents[1]
CLEAN = REPO / "data/clean"
CORR = CLEAN / "bike_lane_corridors"
ALL = CLEAN / "bike_lanes_2952/bike_lanes_2952.shp"
TREAT = 300
RINGS = {"300m-1km": (300, 1000), "1-3km": (1000, 3000)}


def segments(shp):
    """Return [(attrs, Nx2x2 array of line pieces)] from a polyline shapefile."""
    out = []
    with arcpy.da.SearchCursor(str(shp), ["SHAPE@", "SEG_ID", "INSTALLED", "FROM_ST", "TO_ST"],
                               spatial_reference=arcpy.SpatialReference(2952)) as cur:
        for shp_, seg, inst, fr, to in cur:
            pieces = []
            for part in shp_:
                pts = np.array([(p.X, p.Y) for p in part if p])
                if len(pts) > 1:
                    pieces.append(np.stack([pts[:-1], pts[1:]], axis=1))
            out.append(dict(SEG_ID=seg, INSTALLED=inst, FROM_ST=fr, TO_ST=to,
                            pieces=np.concatenate(pieces)))
    return out


def dist(points, pieces):
    """Minimum distance from each point (Mx2) to a set of line pieces (Nx2x2)."""
    if len(pieces) == 0:
        return np.full(len(points), np.inf)
    a, b = pieces[:, 0], pieces[:, 1]
    ab = b - a
    best = np.full(len(points), np.inf)
    for i in range(0, len(points), 200):
        p = points[i:i + 200, None, :]
        t = np.clip(((p - a) * ab).sum(-1) / np.maximum((ab * ab).sum(-1), 1e-9), 0, 1)
        d = np.sqrt(((p - (a + t[..., None] * ab)) ** 2).sum(-1)).min(1)
        best[i:i + 200] = d
    return best


def ols_cluster(y, X, groups):
    """OLS with CR1 cluster-robust standard errors."""
    XtX_inv = np.linalg.inv(X.T @ X)
    beta = XtX_inv @ X.T @ y
    u = y - X @ beta
    meat = np.zeros((X.shape[1], X.shape[1]))
    for g in np.unique(groups):
        s = X[groups == g].T @ u[groups == g]
        meat += np.outer(s, s)
    n, k, G = len(y), X.shape[1], len(np.unique(groups))
    V = XtX_inv @ meat @ XtX_inv * G / (G - 1) * (n - 1) / (n - k)
    return beta, np.sqrt(np.diag(V)), G


# ---------- data ----------
corr = []
for f, name in [("Blooe_bike_lanes_2025.shp", "Bloor St W"), ("Uni_bike_lanes_2025.shp", "University Ave"),
                ("Yonge_bike_lanes_2025.shp", "Yonge St")]:
    corr += [dict(s, corridor=name) for s in segments(CORR / f)]
alls = segments(ALL)

st = pd.read_csv(CLEAN / "stations_2952.csv", parse_dates=["first_trip", "last_trip"])
xy = st[["x_2952", "y_2952"]].to_numpy()
sm = pd.read_csv(CLEAN / "station_month_2019_2025.csv", parse_dates=["month"])
sm["year"] = sm["month"].dt.year
yr = sm.groupby(["station_id", "year"]).agg(trips=("trips_start", "sum"), days=("active_days", "sum"))
yr["monthly"] = yr["trips"] / 12
yr["per_day"] = yr["trips"] / yr["days"]

# ---------- station-event table ----------
rows = []
events = sorted({(c["corridor"], c["INSTALLED"]) for c in corr if 2020 <= c["INSTALLED"] <= 2024})
for corridor, y in events:
    grp = [c for c in corr if c["corridor"] == corridor and c["INSTALLED"] == y]
    ids = {c["SEG_ID"] for c in grp}
    lane = np.concatenate([c["pieces"] for c in grp])
    other = [s["pieces"] for s in alls if y - 1 <= (s["INSTALLED"] or 0) <= y + 1 and s["SEG_ID"] not in ids]
    other = np.concatenate(other) if other else np.empty((0, 2, 2))
    open_ = (st["first_trip"] <= f"{y-1}-01-31") & (st["last_trip"] >= f"{y+1}-12-01")
    d_lane, d_other = dist(xy, lane), dist(xy, other)
    for i in np.where(open_ & (d_lane <= 3000) & (d_other > TREAT))[0]:
        sid = st.at[i, "station_id"]
        b, a = yr.loc[(sid, y - 1)] if (sid, y - 1) in yr.index else None, \
            yr.loc[(sid, y + 1)] if (sid, y + 1) in yr.index else None
        rows.append(dict(corridor=corridor, install_year=y, event=f"{corridor.split()[0]} {y}",
                         station_id=sid, dist_m=d_lane[i],
                         before_monthly=0 if b is None else b["monthly"], after_monthly=0 if a is None else a["monthly"],
                         before_day=np.nan if b is None else b["per_day"], after_day=np.nan if a is None else a["per_day"]))
df = pd.DataFrame(rows)
df.round(3).to_csv(CLEAN / "bike_lane_did_stations.csv", index=False)

# ---------- 1. reproduce first version ----------
print("1. First version (group means, % growth), reproduced:")
h = df[df.dist_m <= 1000].assign(g=lambda d: np.where(d.dist_m <= TREAT, "t", "c"))
rep = h.groupby(["event", "g"])[["before_monthly", "after_monthly"]].mean().unstack()
gr = 100 * (rep["after_monthly"] / rep["before_monthly"] - 1)
print((gr["t"] - gr["c"]).round(1).to_string(), "\n")

# ---------- 2-3. station-level DiD ----------
ev_out, pooled = [], []
for ring, (lo, hi) in RINGS.items():
    for measure, (bcol, acol) in {"mean monthly trips": ("before_monthly", "after_monthly"),
                                  "trips per active day": ("before_day", "after_day")}.items():
        d = df[(df.dist_m <= TREAT) | df.dist_m.between(lo, hi)].copy()
        d["treated"] = (d.dist_m <= TREAT).astype(int)
        d = d[(d[bcol] > 0) & (d[acol] > 0)]
        d["dlog"] = np.log(d[acol] / d[bcol])
        for ev, e in d.groupby("event", sort=False):
            t, c = e[e.treated == 1].dlog, e[e.treated == 0].dlog
            if len(t) == 0 or len(c) == 0:
                continue
            diff = t.mean() - c.mean()
            se = np.sqrt((t.var(ddof=1) if len(t) > 1 else 0) / len(t) + c.var(ddof=1) / len(c))
            ev_out.append(dict(ring=ring, measure=measure, event=ev, n_treated=len(t), n_comparison=len(c),
                               treated_growth_pct=100 * np.expm1(t.mean()), comparison_growth_pct=100 * np.expm1(c.mean()),
                               effect_pct=100 * np.expm1(diff), ci_low_pct=100 * np.expm1(diff - 1.96 * se),
                               ci_high_pct=100 * np.expm1(diff + 1.96 * se)))
        for events_kept, dd in {"all 7 events": d,
                                "installed 2022+ (after COVID)": d[d.install_year >= 2022]}.items():
            E = pd.get_dummies(dd["event"], dtype=float)
            X = np.column_stack([dd["treated"].to_numpy(float), E.to_numpy()])
            b, se, G = ols_cluster(dd["dlog"].to_numpy(), X, dd["station_id"].to_numpy())
            pooled.append(dict(ring=ring, measure=measure, events=events_kept,
                               n_treated=int(dd.treated.sum()), n_obs=len(dd),
                               n_stations=G, effect_pct=100 * np.expm1(b[0]),
                               ci_low_pct=100 * np.expm1(b[0] - 1.96 * se[0]),
                               ci_high_pct=100 * np.expm1(b[0] + 1.96 * se[0]),
                               p=float(2 * norm.sf(abs(b[0] / se[0])))))

ev_out, pooled = pd.DataFrame(ev_out).round(2), pd.DataFrame(pooled).round(3)
ev_out.to_csv(CLEAN / "bike_lane_did_events.csv", index=False)
pooled.to_csv(CLEAN / "bike_lane_did_pooled.csv", index=False)
pd.set_option("display.width", 220)
print("2-3. Station-level effects (treated minus comparison, % change):")
print(ev_out.to_string(index=False), "\n")
print("Pooled over events (event dummies, SE clustered by station):")
print(pooled.to_string(index=False))
