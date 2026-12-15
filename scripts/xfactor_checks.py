"""Descriptive x-factor checks for the "why" paragraphs.

COVID     commuter index, weekend share and casual share by year and zone (trip-weighted)
Tourism   casual share vs attractions within 500 m; trips by calendar month and zone
Business  stations, trips and trips per station per day by zone and year

Writes data/clean/xfactor_checks.csv in long form: check, zone, period, metric, value.
pandas only:
  "C:\\Program Files\\ArcGIS\\Pro\\bin\\Python\\Scripts\\propy.bat" scripts\\xfactor_checks.py
"""
from pathlib import Path
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
CLEAN = REPO / "data/clean"
zone = pd.read_csv(CLEAN / "bike_stations_census.csv")[["station_id", "zone"]]
meas = pd.read_csv(CLEAN / "station_year_measures.csv").merge(zone, on="station_id")
rates = pd.read_csv(CLEAN / "station_year_rates.csv").merge(zone, on="station_id")
fac = pd.read_csv(CLEAN / "station_factors.csv")
month = pd.read_csv(CLEAN / "station_month_2019_2025.csv", parse_dates=["month"]).merge(zone, on="station_id")
assert meas.zone.notna().all() and rates.zone.notna().all() and month.zone.notna().all()
rows = []


def add(check, z, period, metric, value):
    rows.append({"check": check, "zone": z, "period": str(period), "metric": metric, "value": round(float(value), 4)})


def weighted(g, col):
    return (g[col] * g.trips).sum() / g.trips.sum()


# --- COVID: did rush-hour use fall and come back, and did downtown fall more? --------------
both = meas.assign(zone_all="All")
for zcol in ("zone", "zone_all"):
    for (z, y), g in both.groupby([zcol, "year"]):
        for col in ("commuter_index", "weekend_share", "casual_share"):
            add("covid", z, y, f"{col}_trip_weighted", weighted(g, col))

# --- Tourism ---------------------------------------------------------------------------------
# casual_share is 62% in 2022 and 94% in 2023, vs 23-40% in the other years. The raw files were checked: the labels
# are read correctly, but the raw files themselves tag most 2022-23 trips as casual, so those years
# can't be compared with the others (the raw files label most trips casual in those years). Leave them out.
BAD_CASUAL = {2022, 2023}
t = meas[~meas.year.isin(BAD_CASUAL)].merge(fac[["station_id", "year", "n_attractions_500m"]],
                                            on=["station_id", "year"])
for z, g in list(t.groupby("zone")) + [("All", t)]:
    add("tourism", z, "2019-2021, 2024-2025", "pearson_casual_share_vs_attractions", g.casual_share.corr(g.n_attractions_500m))
    add("tourism", z, "2019-2021, 2024-2025", "spearman_casual_share_vs_attractions",
        g.casual_share.corr(g.n_attractions_500m, method="spearman"))
t["attr_group"] = pd.cut(t.n_attractions_500m, [-1, 0, 2, 5, 1000], labels=["0", "1-2", "3-5", "6+"])
for grp, g in t.groupby("attr_group", observed=True):
    add("tourism", "All", f"attractions {grp}", "casual_share_trip_weighted", weighted(g, "casual_share"))
    add("tourism", "All", f"attractions {grp}", "n_station_years", len(g))
# casual share by month is not in the clean tables; trips by calendar month shows the summer peak
month["cal_month"] = month.month.dt.month
for z, g in list(month.groupby("zone")) + [("All", month)]:
    by_m = g.groupby("cal_month").trips_start.sum()
    for m, v in (by_m / by_m.sum() * 100).items():
        add("tourism", z, f"month {m:02d}", "pct_of_year_trips_2019_2025", v)
    add("tourism", z, "Jun-Sep", "pct_of_year_trips_2019_2025", by_m.loc[6:9].sum() / by_m.sum() * 100)

# --- Business: how much use does each zone get per station? --------------------------------
for (z, y), g in list(rates.groupby(["zone", "year"])) + [(("All", y), g) for y, g in rates.groupby("year")]:
    add("business", z, y, "n_stations", g.station_id.nunique())
    add("business", z, y, "trips", g.trips.sum())
    add("business", z, y, "trips_per_station_per_active_day", g.trips.sum() / g.active_days.sum())
    add("business", z, y, "median_station_trips_per_active_day", g.trips_per_active_day.median())
for y, g in rates.groupby("year"):
    sub = g[g.zone == "Suburb"]
    add("business", "Suburb", y, "pct_of_stations", sub.station_id.nunique() / g.station_id.nunique() * 100)
    add("business", "Suburb", y, "pct_of_trips", sub.trips.sum() / g.trips.sum() * 100)

out = pd.DataFrame(rows)
out.to_csv(CLEAN / "xfactor_checks.csv", index=False)
print(f"wrote {CLEAN / 'xfactor_checks.csv'} ({len(out)} rows)")

pd.set_option("display.width", 160)
pv = lambda chk, metric: out[(out.check == chk) & (out.metric == metric)].pivot(index="period", columns="zone", values="value")
print("\nCOVID: commuter index (trip-weighted)"); print(pv("covid", "commuter_index_trip_weighted").round(3))
print("\nCOVID: weekend share"); print(pv("covid", "weekend_share_trip_weighted").round(3))
print("\nCasual share"); print(pv("covid", "casual_share_trip_weighted").round(3))
print("\nTourism:"); print(out[(out.check == "tourism") & ~out.period.str.startswith("month")].to_string(index=False))
print("\nBusiness: trips per station per active day"); print(pv("business", "trips_per_station_per_active_day").round(1))
print("\nBusiness: number of stations"); print(pv("business", "n_stations"))
print("\nSuburb share of stations vs trips (%)")
print(pd.concat([pv("business", "pct_of_stations")["Suburb"].rename("stations"),
                 pv("business", "pct_of_trips")["Suburb"].rename("trips")], axis=1).round(1))
