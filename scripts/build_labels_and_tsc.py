"""Commuter / leisure / mixed labels and the Time Series Clustering input (workflow step 8).

Usage: python build_labels_and_tsc.py <clean_dir> <out_dir>
  clean_dir needs station_year_measures.csv, station_weekday_hour_profile.csv,
  stations_2952.csv and station_factors.csv (for the zone of each station).

Outputs (in out_dir):
  station_year_labels.csv   one row per station-year: commuter / leisure / mixed / too few trips
  station_labels.csv        one row per station: its most common label over its years
  tsc_hour_profile.csv      long table for an hourly Space-Time Cube (24 one-hour steps)
  labels_summary.txt        label shares by zone and year
"""
import sys
from pathlib import Path
import pandas as pd

MIN_TRIPS_YEAR = 100     # station-years with fewer trips get no label (shares too noisy)
MIN_TRIPS_TSC = 1000     # stations need this many trips over 2019-2025 to enter the clustering

clean, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)

yr = pd.read_csv(clean / "station_year_measures.csv")
st = pd.read_csv(clean / "stations_2952.csv")
zone = (pd.read_csv(clean / "station_factors.csv")[["station_id", "zone"]]
        .drop_duplicates("station_id"))

# 1. Station-year labels: compare with that year's citywide medians
ok = (yr["trips"] >= MIN_TRIPS_YEAR) & yr["commuter_index"].notna()
med = yr[ok].groupby("year")[["commuter_index", "weekend_share"]].median()
yr = yr.join(med, on="year", rsuffix="_median")
hi_c = yr["commuter_index"] >= yr["commuter_index_median"]
hi_w = yr["weekend_share"] >= yr["weekend_share_median"]
yr["label"] = "mixed"
yr.loc[hi_c & ~hi_w, "label"] = "commuter"
yr.loc[~hi_c & hi_w, "label"] = "leisure"
yr.loc[~ok, "label"] = "too few trips"
yr = yr.merge(zone, on="station_id", how="left")
yr[["station_id", "year", "zone", "trips", "commuter_index", "commuter_index_median",
    "weekend_share", "weekend_share_median", "label"]].to_csv(
    out / "station_year_labels.csv", index=False)

# 2. One label per station (most common over its labelled years; ties -> mixed)
lab = yr[ok]
def mode(s):
    c = s.value_counts()
    return c.index[0] if (c == c.iloc[0]).sum() == 1 else "mixed"
per = lab.groupby("station_id").agg(label=("label", mode), years_labelled=("label", "size"),
                                    share_commuter=("label", lambda s: (s == "commuter").mean().round(3)),
                                    share_leisure=("label", lambda s: (s == "leisure").mean().round(3)))
per = per.reset_index().merge(zone, on="station_id", how="left").merge(
    st[["station_id", "x_2952", "y_2952", "trips_2019_2025"]], on="station_id")
per.to_csv(out / "station_labels.csv", index=False)

# 3. Hourly-profile table for Time Series Clustering: one row per station per hour.
#    Hours are stored as times on an arbitrary day so ArcGIS can build 24 one-hour steps.
hp = pd.read_csv(clean / "station_weekday_hour_profile.csv")
keep = st.loc[st["trips_2019_2025"] >= MIN_TRIPS_TSC, "station_id"]
hp = hp[hp["station_id"].isin(keep)]
long = hp.melt(id_vars="station_id", var_name="h", value_name="share")
long["hour"] = long["h"].str[1:].astype(int)
long["hour_time"] = (pd.Timestamp("2000-01-03") + pd.to_timedelta(long["hour"], "h")).dt.strftime(
    "%Y-%m-%d %H:%M:%S")
long = long.sort_values(["station_id", "hour"])[["station_id", "hour", "hour_time", "share"]]
long.to_csv(out / "tsc_hour_profile.csv", index=False)

# 4. Summary
lines = [f"Station-year labels (min {MIN_TRIPS_YEAR} trips per station-year)", ""]
t = pd.crosstab(lab["zone"], lab["label"], normalize="index").mul(100).round(1)
lines += ["% of labelled station-years by zone:", t.to_string(), ""]
t = pd.crosstab([lab["zone"], lab["year"]], lab["label"], normalize="index").mul(100).round(0)
lines += ["% by zone and year:", t.to_string(), ""]
lines += ["Yearly medians used:", med.round(4).to_string(), ""]
lines += [f"Unlabelled (too few trips): {(~ok).sum()} of {len(yr)} station-years", ""]
lines += ["Station labels (most common over each station's years):",
          pd.crosstab(per["zone"], per["label"], margins=True).to_string(), ""]
lines += [f"TSC input: {hp['station_id'].nunique()} stations with >= {MIN_TRIPS_TSC} trips, "
          f"24 hourly steps, {len(long)} rows"]
(out / "labels_summary.txt").write_text("\n".join(lines))
print("\n".join(lines))
