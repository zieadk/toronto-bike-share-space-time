"""Tie the commuter/leisure labels and hourly clusters to real-world factors
(every result needs a "why").

1. Exports the Time Series Clustering result from the hourly cube to
   data/clean/station_hour_clusters.csv (station_id, cluster, cluster_name).
2. Profiles each cluster and each station label with the same factors as the regression
   (lanes, transit, density, income, nearby stations, attractions, parks, cycling to work,
   work from home, NIA) plus casual share (2024-25), summer share and opening year.
   -> data/clean/cluster_label_factor_profile.csv
3. Logit models on station-years: what makes a station-year "leisure" or "commuter"?
   Same variables as regression Model 2, year dummies, SE clustered by station.
   Reported as average marginal effects (percentage points).
   -> data/clean/label_logit_results.csv

Needs the cube scripts/arcgis/cubes/cube_hour_profile.nc (built in ArcGIS Pro, not stored here).
Run:  "C:\\Program Files\\ArcGIS\\Pro\\bin\\Python\\Scripts\\propy.bat" scripts\\explain_labels_clusters.py
"""
from pathlib import Path
import numpy as np
import pandas as pd
import netCDF4
import statsmodels.formula.api as smf

REPO = Path(__file__).resolve().parents[1]
CLEAN = REPO / "data/clean"
CUBE = REPO / "scripts/arcgis/cubes/cube_hour_profile.nc"
NAMES = {1: "8 am peak", 2: "Evening", 3: "5 pm peak"}
pd.set_option("display.width", 220)

# ---- 1. clusters out of the cube ----
nc = netCDF4.Dataset(CUBE)
cl = pd.DataFrame({"station_id": np.asarray(nc["STATION_ID"][0, :]),
                   "cluster": np.asarray(nc["TSCLUST_SHARE_NONE_ZEROS_CLUSTER"][:]),
                   "is_medoid": np.asarray(nc["TSCLUST_SHARE_NONE_ZEROS_CENTER"][:])})
cl["cluster_name"] = cl["cluster"].map(NAMES)
cl.to_csv(CLEAN / "station_hour_clusters.csv", index=False)

# ---- station-year factor table (same build as regression.py) ----
rates = pd.read_csv(CLEAN / "station_year_rates.csv")
dist = pd.read_csv(CLEAN / "station_year_distances.csv")
census = pd.read_csv(CLEAN / "bike_stations_census.csv")[["station_id", "POP_DENS_KM2", "MED_HH_INC_2020"]]
fac = pd.read_csv(CLEAN / "station_factors.csv")
meas = pd.read_csv(CLEAN / "station_year_measures.csv")[["station_id", "year", "casual_share"]]
lab = pd.read_csv(CLEAN / "station_year_labels.csv")[["station_id", "year", "label"]]
df = (lab.merge(fac, on=["station_id", "year"], how="left")
      .merge(dist, on=["station_id", "year"], how="left")
      .merge(census, on="station_id", how="left")
      .merge(rates[["station_id", "year", "trips_per_active_day", "short_year"]], on=["station_id", "year"], how="left")
      .merge(meas, on=["station_id", "year"], how="left"))

sm = pd.read_csv(CLEAN / "station_month_2019_2025.csv", parse_dates=["month"])
summer = (sm.assign(s=sm.month.dt.month.between(6, 9) * sm.trips_start)
          .groupby("station_id")[["s", "trips_start"]].sum())
summer = (summer.s / summer.trips_start).rename("summer_share")
st = pd.read_csv(CLEAN / "stations_2952.csv", parse_dates=["first_trip"])
st["first_year"] = st.first_trip.dt.year

# ---- 2. profiles ----
cols = {"dist_lane_m": "median", "dist_transit_m": "median", "POP_DENS_KM2": "median",
        "MED_HH_INC_2020": "median", "n_stations_500m": "median", "n_attractions_500m": "mean",
        "dist_green_m": "median", "pct_bicycle": "median", "pct_work_home": "median", "nia": "mean"}
per_station = df.groupby("station_id").agg({**{c: "mean" for c in cols}, "zone": "first"})
casual = df[df.year.isin([2024, 2025])].groupby("station_id").casual_share.mean()
per_station = (per_station.join(casual).join(summer)
               .join(st.set_index("station_id").first_year)
               .join(cl.set_index("station_id")[["cluster_name"]]))
modal = pd.read_csv(CLEAN / "station_labels.csv").set_index("station_id").label
per_station = per_station.join(modal)
agg = {**cols, "casual_share": "median", "summer_share": "median", "first_year": "median"}


def profile(by):
    g = per_station.dropna(subset=[by]).groupby(by)
    p = g.agg(agg)
    p.insert(0, "n_stations", g.size())
    p.insert(1, "pct_suburb", g.zone.apply(lambda z: 100 * (z == "Suburb").mean()))
    return p.reset_index().rename(columns={by: "group"}).assign(grouping=by)


prof = pd.concat([profile("cluster_name"), profile("label")]).round(3)
prof.to_csv(CLEAN / "cluster_label_factor_profile.csv", index=False)
print("Factor profile by cluster and by station label:")
print(prof.drop(columns="grouping").to_string(index=False))

# ---- 3. logit: what makes a station-year leisure / commuter ----
d = df[(df.label != "too few trips") & (df.short_year == 0)].dropna(
    subset=["dist_lane_m", "dist_transit_m", "POP_DENS_KM2", "MED_HH_INC_2020", "n_stations_500m"]).copy()
d["log_lane"] = np.log(d.dist_lane_m + 1)
d["log_transit"] = np.log(d.dist_transit_m + 1)
d["log_popdens"] = np.log(d.POP_DENS_KM2)
d["log_income"] = np.log(d.MED_HH_INC_2020)
d["suburb"] = (d.zone == "Suburb").astype(int)
d["log_attractions"] = np.log(d.n_attractions_500m + 1)
d["log_green"] = np.log(d.dist_green_m + 1)
rhs = ("log_lane + log_transit + log_popdens + log_income + suburb + n_stations_500m + "
       "log_attractions + log_green + pct_bicycle + nia + C(year)")
rows = []
for outcome in ("leisure", "commuter"):
    d["y"] = (d.label == outcome).astype(int)
    m = smf.logit(f"y ~ {rhs}", d).fit(disp=0, cov_type="cluster", cov_kwds={"groups": d.station_id})
    me = m.get_margeff().summary_frame()
    for term, r in me.iterrows():
        if term.startswith("C(year)"):
            continue
        rows.append(dict(outcome=outcome, term=term, ame_pct_points=100 * r["dy/dx"],
                         ci_low=100 * r["Conf. Int. Low"], ci_high=100 * r["Cont. Int. Hi."],
                         p=r["Pr(>|z|)"], n=int(m.nobs), pseudo_r2=m.prsquared))
res = pd.DataFrame(rows).round(4)
res.to_csv(CLEAN / "label_logit_results.csv", index=False)
print("\nAverage marginal effects (percentage points of probability), SE clustered by station:")
print(res.to_string(index=False))
