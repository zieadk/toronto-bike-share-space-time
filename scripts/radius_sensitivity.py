"""Does the 500 m radius matter? Re-count nearby stations and attractions within 300 m and rerun
regression Model 2 and the leisure/commuter logits.

Why: the research we cite measures station catchments at 300 m (Kabra et al. 2020: ~80% of use
comes from within 300 m; Tran et al. 2015 use a 300 m buffer), while other studies use 1/4-1/2 mile
(400-800 m; Buck & Buehler 2012 use 1/2 mile). Our factors used 500 m. This checks that the
conclusions do not depend on that choice.

Counting rules are the same as build_factors.py (other stations active that year; the 178 City
attractions, current snapshot). Output: data/clean/radius_sensitivity.csv
Run:  "C:\\Program Files\\ArcGIS\\Pro\\bin\\Python\\Scripts\\propy.bat" scripts\\radius_sensitivity.py
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

REPO = Path(__file__).resolve().parents[1]
RAW, CLEAN = REPO / "data/raw", REPO / "data/clean"

st = pd.read_csv(CLEAN / "stations_2952.csv")
st["y0"], st["y1"] = st.first_trip.str[:4].astype(int), st.last_trip.str[:4].astype(int)
ids = st.station_id.to_numpy()
xy = st[["x_2952", "y_2952"]].to_numpy()
d = np.hypot(xy[:, None, 0] - xy[None, :, 0], xy[:, None, 1] - xy[None, :, 1])
pos = {s: i for i, s in enumerate(ids)}
g = json.load(open(RAW / "places_of_interest_2952.geojson"))
att = np.array([f["geometry"]["coordinates"][0] for f in g["features"]])
da = np.hypot(xy[:, None, 0] - att[None, :, 0], xy[:, None, 1] - att[None, :, 1])

rates = pd.read_csv(CLEAN / "station_year_rates.csv")
dist = pd.read_csv(CLEAN / "station_year_distances.csv")
census = pd.read_csv(CLEAN / "bike_stations_census.csv")[["station_id", "zone", "POP_DENS_KM2", "MED_HH_INC_2020"]]
fac = pd.read_csv(CLEAN / "station_factors.csv").drop(columns="zone")
lab = pd.read_csv(CLEAN / "station_year_labels.csv")[["station_id", "year", "label"]]
df = (rates[rates.short_year == 0].merge(dist, on=["station_id", "year"]).merge(census, on="station_id")
      .merge(fac, on=["station_id", "year"]).merge(lab, on=["station_id", "year"], how="left"))

for R in (300, 500):
    near = (d <= R) & ~np.eye(len(ids), dtype=bool)
    y0, y1 = st.y0.to_numpy(), st.y1.to_numpy()
    df[f"n_st_{R}"] = [int((near[pos[s]] & (y0 <= y) & (y1 >= y)).sum()) for s, y in zip(df.station_id, df.year)]
    df[f"log_att_{R}"] = np.log(df.station_id.map(dict(zip(ids, (da <= R).sum(axis=1)))) + 1)
assert (df.n_st_500 == df.n_stations_500m).all(), "500 m recount does not match station_factors.csv"

df["log_lane"] = np.log(df.dist_lane_m + 1)
df["log_transit"] = np.log(df.dist_transit_m + 1)
df["log_popdens"] = np.log(df.POP_DENS_KM2)
df["log_income"] = np.log(df.MED_HH_INC_2020)
df["suburb"] = (df.zone == "Suburb").astype(int)
df["log_green"] = np.log(df.dist_green_m + 1)

rows = []
for R in (500, 300):
    rhs = (f"log_lane + log_transit + log_popdens + log_income + suburb + n_st_{R} + log_att_{R} + "
           "log_green + pct_bicycle + nia + C(year)")
    m = smf.ols(f"log_trips_per_active_day ~ {rhs}", df).fit(cov_type="cluster", cov_kwds={"groups": df.station_id})
    for term in (f"n_st_{R}", f"log_att_{R}", "suburb", "log_lane", "nia"):
        rows.append(dict(model="Model 2 (log trips/day)", radius_m=R, term=term.replace(f"_{R}", ""),
                         coef=m.params[term], p=m.pvalues[term], r2=m.rsquared, n=int(m.nobs)))
    L = df[df.label.notna() & (df.label != "too few trips")].copy()
    for outcome in ("leisure", "commuter"):
        L["y"] = (L.label == outcome).astype(int)
        lg = smf.logit(f"y ~ {rhs}", L).fit(disp=0, cov_type="cluster", cov_kwds={"groups": L.station_id})
        me = lg.get_margeff().summary_frame()
        for term in (f"n_st_{R}", f"log_att_{R}", "suburb", "log_transit", "log_green"):
            rows.append(dict(model=f"logit {outcome} (AME, pct points)", radius_m=R, term=term.replace(f"_{R}", ""),
                             coef=100 * me.loc[term, "dy/dx"], p=me.loc[term, "Pr(>|z|)"], r2=lg.prsquared, n=int(lg.nobs)))
out = pd.DataFrame(rows).round(4)
out.to_csv(CLEAN / "radius_sensitivity.csv", index=False)
pd.set_option("display.width", 200)
print(out.pivot_table(index=["model", "term"], columns="radius_m", values=["coef", "p"]).round(3).to_string())
print("\nMean other stations within 300 m / 500 m by zone:")
print(df.groupby("zone")[["n_st_300", "n_st_500"]].mean().round(2))
