"""Trips per active day for each station-year (the regression's dependent variable).

Active days in year Y = the sum of `active_days` over the station's months in Y in
station_month_2019_2025.csv. That file has a row only for months with at
least one trip, and each month's active days are the days between the station's first and
last trip, clipped to the month. So a month with no trips (station out of service, e.g.
removed for construction) adds no active days. 252 station-years have such gaps; the old
first-to-last-trip span counted them as active and understated those stations' rates.

Writes data/clean/station_year_rates.csv:
  station_id, year, trips, active_days, trips_per_active_day, log_trips_per_active_day,
  short_year (fewer than 30 active days: rate is noisy, leave out of models)

Run with any Python 3:  python scripts/station_year_rates.py
"""
import csv
import math
from collections import defaultdict
from pathlib import Path

CLEAN = Path(__file__).resolve().parents[1] / "data/clean"
SHORT = 30

days, month_trips = defaultdict(int), defaultdict(int)
with open(CLEAN / "station_month_2019_2025.csv", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        k = (r["station_id"], int(r["month"][:4]))
        days[k] += int(r["active_days"])
        month_trips[k] += int(r["trips_start"])

rows, n_short = [], 0
with open(CLEAN / "station_year_measures.csv", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        k = (r["station_id"], int(r["year"]))
        trips = int(r["trips"])
        assert month_trips[k] == trips, f"{k}: station_month and station_year_measures disagree"
        rate = trips / days[k]
        short = days[k] < SHORT
        n_short += short
        rows.append([k[0], k[1], trips, days[k], round(rate, 4), round(math.log(rate), 4), int(short)])

out = CLEAN / "station_year_rates.csv"
with open(out, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["station_id", "year", "trips", "active_days", "trips_per_active_day",
                "log_trips_per_active_day", "short_year"])
    w.writerows(rows)
print(f"{out.name}: {len(rows)} station-years, {n_short} with fewer than {SHORT} active days")
