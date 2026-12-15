"""
GGR444 Group 10 - Bike Share Toronto ridership preprocessing (2019-2025).

Reads the yearly ridership zips from Toronto Open Data, cleans the trips,
locates every station from the live station feed, and writes the tables the
group needs for ArcGIS Pro into an output folder (data/clean).

All coordinates are written in EPSG:2952 (NAD83(CSRS) / MTM zone 10) as x/y
columns in metres, plus lat/lon for reference.

Stations removed before today are located from Internet Archive copies of the
station feed (web.archive.org snapshots of the GBFS station_information file).

Usage:
    python preprocess_ridership.py <folder with bikeshare-ridership-YYYY.zip>
                                   <folder with archived station_information_*.json>
                                   <output folder>
"""

import gzip
import io
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd
from pyproj import Transformer

YEARS = range(2019, 2026)
STATION_FEED = "https://tor.publicbikesystem.net/customer/gbfs/v2/en/station_information"
MIN_SECONDS, MAX_SECONDS = 60, 24 * 3600
PEAK_HOURS = set(range(7, 10)) | set(range(16, 19))  # 7-10 a.m. and 4-7 p.m.

# Column names change between years ("Trip  Duration", "Trip_Duration", ...),
# so every header is reduced to lowercase letters before matching.
COLUMNS = {
    "tripid": "trip_id",
    "tripduration": "duration_s",
    "startstationid": "start_id",
    "starttime": "start_time",
    "endstationid": "end_id",
    "endtime": "end_time",
    "usertype": "user_type",
}


def key(name):
    return "".join(ch for ch in name.lower() if ch.isalpha())


def csv_members(zf, prefix=""):
    """Yield (name, bytes) for every CSV in a zip, including zips nested inside it (2022-11)."""
    for member in sorted(zf.namelist()):
        low = member.lower()
        if "__macosx" in low:
            continue
        if low.endswith(".zip"):
            with zipfile.ZipFile(io.BytesIO(zf.read(member))) as inner:
                yield from csv_members(inner, prefix + member + "/")
        elif low.endswith(".csv"):
            yield prefix + member, zf.read(member)


def read_year(zip_path):
    """Yield one raw DataFrame per monthly or quarterly CSV inside a year's zip."""
    with zipfile.ZipFile(zip_path) as zf:
        for member, raw in csv_members(zf):
            for enc in ("utf-8-sig", "cp1252"):
                try:
                    df = pd.read_csv(io.BytesIO(raw), encoding=enc, dtype=str)
                    break
                except UnicodeDecodeError:
                    continue
            df = df.rename(columns={c: COLUMNS[key(c)] for c in df.columns if key(c) in COLUMNS})
            missing = set(COLUMNS.values()) - set(df.columns)
            if missing:
                raise ValueError(f"{zip_path.name}/{member} is missing {sorted(missing)}")
            yield member, df[list(COLUMNS.values())]


TIME_FORMATS = ["%m/%d/%Y %H:%M", "%m/%d/%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"]


def parse_times(s):
    """Older files use 01/31/2019 00:08, newer ones 2025-01-31 00:08:37; keep the format that fits."""
    best = None
    for fmt in TIME_FORMATS:
        parsed = pd.to_datetime(s, format=fmt, errors="coerce")
        if best is None or parsed.notna().sum() > best.notna().sum():
            best = parsed
    return best


def clean(df, log):
    n = len(df)
    df = df.copy()
    df["duration_s"] = pd.to_numeric(df["duration_s"], errors="coerce")
    df["start_id"] = pd.to_numeric(df["start_id"], errors="coerce").astype("Int64")
    df["end_id"] = pd.to_numeric(df["end_id"], errors="coerce").astype("Int64")
    df["start_time"] = parse_times(df["start_time"])
    df["end_time"] = parse_times(df["end_time"])

    # Trips are counted at their start station, so a missing end station only keeps
    # a trip out of the end counts (groupby skips the missing ID); it is not dropped.
    log["missing end station (kept, not in end counts)"] = (
        log.get("missing end station (kept, not in end counts)", 0)
        + int((df["end_id"].isna() & df["start_id"].notna()).sum()))
    bad = {
        "missing start station id": df["start_id"].isna(),
        "bad timestamp": df["start_time"].isna(),
        "under 60 s": df["duration_s"] < MIN_SECONDS,
        "over 24 h": df["duration_s"] > MAX_SECONDS,
    }
    drop = pd.Series(False, index=df.index)
    for reason, mask in bad.items():
        new = mask.fillna(False) & ~drop
        log[reason] = log.get(reason, 0) + int(new.sum())
        drop |= new
    df = df[~drop].drop_duplicates("trip_id")
    log["duplicate trip id"] = log.get("duplicate trip id", 0) + (n - int(drop.sum()) - len(df))
    df["casual"] = df["user_type"].str.contains("casual", case=False, na=False)
    return df


def feed_table(stations, source):
    st = pd.DataFrame(stations)
    st = st.reindex(columns=["station_id", "name", "lat", "lon", "capacity"])
    st["station_id"] = pd.to_numeric(st["station_id"], errors="coerce").astype("Int64")
    st["coord_source"] = source
    return st.dropna(subset=["station_id", "lat", "lon"])


def load_stations(archive_dir):
    """Current station feed first; stations removed since then take their location
    from the newest Internet Archive copy of the feed that lists them."""
    with urllib.request.urlopen(STATION_FEED, timeout=60) as resp:
        tables = [feed_table(json.load(resp)["data"]["stations"], "current feed")]
    for path in sorted(Path(archive_dir).glob("station_information_*.json"), reverse=True):
        raw = path.read_bytes()
        if raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        snapshot = path.stem.split("_")[-1]
        tables.append(feed_table(json.loads(raw)["data"]["stations"],
                                 f"archive {snapshot[:4]}-{snapshot[4:6]}-{snapshot[6:8]}"))
    st = pd.concat(tables).drop_duplicates("station_id", keep="first")
    to_mtm = Transformer.from_crs(4326, 2952, always_xy=True)
    st["x_2952"], st["y_2952"] = to_mtm.transform(st["lon"].values, st["lat"].values)
    return st


def main(raw_dir, archive_dir, out_dir):
    raw_dir, out_dir = Path(raw_dir), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    log, rows_in = {}, 0
    month_parts, hour_parts, dow_parts, year_parts, end_parts, seen_parts = [], [], [], [], [], []

    for year in YEARS:
        zip_path = raw_dir / f"bikeshare-ridership-{year}.zip"
        if not zip_path.exists():
            sys.exit(f"Missing {zip_path}")
        for member, df in read_year(zip_path):
            rows_in += len(df)
            df = clean(df, log)
            df = df[df["start_time"].dt.year == year]
            print(f"{year} {member}: {len(df):,} trips kept")

            month = df["start_time"].dt.to_period("M").dt.to_timestamp()
            weekday = df["start_time"].dt.dayofweek < 5
            hour = df["start_time"].dt.hour

            month_parts.append(df.groupby(["start_id", month]).size().rename("trips_start"))
            end_month = df["end_time"].dt.to_period("M").dt.to_timestamp()
            end_parts.append(df.groupby(["end_id", end_month]).size().rename("trips_end"))
            hour_parts.append(df[weekday].groupby(["start_id", hour[weekday]]).size())
            dow_parts.append(df.groupby(["start_id", df["start_time"].dt.dayofweek]).size())
            year_parts.append(pd.DataFrame({
                "station_id": df["start_id"],
                "year": year,
                "trips": 1,
                "peak_weekday": weekday & hour.isin(PEAK_HOURS),
                "weekday": weekday,
                "weekend": ~weekday,
                "casual": df["casual"],
            }).groupby(["station_id", "year"]).sum())
            # first and last day each station was used, at either end of a trip
            seen = pd.concat([
                df[["start_id", "start_time"]].set_axis(["station_id", "t"], axis=1),
                df[["end_id", "end_time"]].set_axis(["station_id", "t"], axis=1),
            ]).dropna()
            seen_parts.append(seen.groupby("station_id")["t"].agg(["min", "max"]))

    stations = load_stations(archive_dir)
    known = set(stations["station_id"])

    # station-month table: trip starts, trip ends and days in service
    sm = pd.concat(month_parts).groupby(level=[0, 1]).sum()
    sm.index.names = ["station_id", "month"]
    ends = pd.concat(end_parts).groupby(level=[0, 1]).sum()
    ends.index.names = ["station_id", "month"]
    sm = sm.to_frame().join(ends, how="left").fillna({"trips_end": 0}).reset_index()
    sm = sm[sm["month"].dt.year.isin(YEARS)]

    seen = pd.concat(seen_parts).groupby(level=0).agg({"min": "min", "max": "max"})
    seen.columns = ["first_trip", "last_trip"]
    sm = sm.merge(seen, left_on="station_id", right_index=True)
    month_end = sm["month"] + pd.offsets.MonthEnd(0)
    start = sm[["month", "first_trip"]].max(axis=1).dt.normalize()
    stop = pd.concat([month_end, sm["last_trip"]], axis=1).min(axis=1).dt.normalize()
    sm["active_days"] = ((stop - start).dt.days + 1).clip(lower=1)
    sm["trips_per_active_day"] = (sm["trips_start"] / sm["active_days"]).round(3)

    unmatched = sorted(int(s) for s in set(sm["station_id"]) - known)
    unmatched_trips = int(sm.loc[sm["station_id"].isin(unmatched), "trips_start"].sum())
    sm = sm[sm["station_id"].isin(known)]
    sm = sm.merge(stations[["station_id", "x_2952", "y_2952"]], on="station_id")
    sm["month"] = sm["month"].dt.strftime("%Y-%m-%d")
    sm[["station_id", "month", "trips_start", "trips_end", "active_days",
        "trips_per_active_day", "x_2952", "y_2952"]].sort_values(["station_id", "month"]).to_csv(
        out_dir / "station_month_2019_2025.csv", index=False)

    # stations layer
    totals = sm.groupby("station_id")["trips_start"].sum().rename("trips_2019_2025")
    st = stations.merge(totals, left_on="station_id", right_index=True)
    st = st.merge(seen, left_on="station_id", right_index=True)
    st["first_trip"] = st["first_trip"].dt.strftime("%Y-%m-%d")
    st["last_trip"] = st["last_trip"].dt.strftime("%Y-%m-%d")
    st["full_period"] = (st["first_trip"] <= "2019-01-31") & (st["last_trip"] >= "2025-12-01")
    st.round({"x_2952": 2, "y_2952": 2}).sort_values("station_id").to_csv(
        out_dir / "stations_2952.csv", index=False)

    # weekday 24-hour profile and day-of-week profile (Time Series Clustering)
    hp = pd.concat(hour_parts).groupby(level=[0, 1]).sum().unstack(fill_value=0)
    hp = hp.reindex(columns=range(24), fill_value=0)
    hp = hp.div(hp.sum(axis=1), axis=0).round(5)
    hp.columns = [f"h{h:02d}" for h in hp.columns]
    hp = hp[hp.index.isin(known)].rename_axis("station_id").reset_index()
    hp.to_csv(out_dir / "station_weekday_hour_profile.csv", index=False)

    dp = pd.concat(dow_parts).groupby(level=[0, 1]).sum().unstack(fill_value=0)
    dp = dp.reindex(columns=range(7), fill_value=0)
    dp = dp.div(dp.sum(axis=1), axis=0).round(5)
    dp.columns = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
    dp = dp[dp.index.isin(known)].rename_axis("station_id").reset_index()
    dp.to_csv(out_dir / "station_dayofweek_profile.csv", index=False)

    # station-year usage measures
    yr = pd.concat(year_parts).groupby(level=[0, 1]).sum().reset_index()
    yr = yr[yr["station_id"].isin(known)]
    yr["commuter_index"] = (yr["peak_weekday"] / yr["weekday"].where(yr["weekday"] > 0)).round(4)
    yr["weekend_share"] = (yr["weekend"] / yr["trips"]).round(4)
    yr["casual_share"] = (yr["casual"] / yr["trips"]).round(4)
    yr[["station_id", "year", "trips", "commuter_index", "weekend_share", "casual_share"]].to_csv(
        out_dir / "station_year_measures.csv", index=False)

    kept = int(sm["trips_start"].sum())
    report = [
        "Bike Share Toronto preprocessing report, 2019-2025",
        f"Trip rows read: {rows_in:,}",
        *[f"{'Note' if 'kept' in reason else 'Dropped'} ({reason}): {count:,}"
          for reason, count in log.items()],
        "Station locations from the current feed: "
        f"{int((st['coord_source'] == 'current feed').sum()):,}; from archived feeds: "
        f"{int((st['coord_source'] != 'current feed').sum()):,}",
        f"Stations in no feed, current or archived (no coordinates): {len(unmatched)}"
        f" stations, {unmatched_trips:,} trips dropped",
        f"Trips kept in station_month: {kept:,}",
        f"Stations in stations_2952.csv: {len(st):,}"
        f" ({int(st['full_period'].sum()):,} open for the full period)",
        "Coordinates: EPSG:2952 NAD83(CSRS) / MTM zone 10, metres (x_2952, y_2952)",
        f"Unmatched station IDs: {unmatched}",
    ]
    (out_dir / "preprocessing_report.txt").write_text("\n".join(report) + "\n", encoding="utf-8")
    print("\n".join(report))


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2], sys.argv[3])
