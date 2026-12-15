"""Per-year distances from each Bike Share station to the nearest bike lane and rapid
transit station (workflow step 9), counting only what existed in that year.

Outputs
  data/clean/ttc_rapid_transit_stations_dated.csv  TTC CSV + Line 3 rows + open/close dates
  data/clean/station_year_distances.csv            station_id, year, dist_lane_m, dist_transit_m
  GGR444_Group10.gdb: transit_stations_dated, cycling_network (both EPSG:2952)

Rules
  Transit: a station counts in year Y only if it was open for all of Y.
    Lines 1, 2, 4: open before 2019, count every year.
    Line 3 (Scarborough RT): closed 2023-07-24, counts 2019-2022. Its 6 stations are not in
      the 2026 TTC CSV; coordinates are added below and checked against the 2019 TTC subway
      shapefile. Kennedy reuses the Line 2 Kennedy coordinates.
    Line 5 (opened 2026-02-08) and Line 6 (opened 2025-12-07): count for no year.
  Bike lanes: a segment counts in year Y if INSTALLED <= Y and either side of the street is
    dedicated infrastructure (bike lane, cycle track, multi-use trail). Sharrows, signed
    routes, park roads and trail entrances are not lanes.
  Rows: one per station-year in data/clean/station_year_measures.csv (years with trips).

Run with ArcGIS Pro closed:
  "C:\\Program Files\\ArcGIS\\Pro\\bin\\Python\\Scripts\\propy.bat" scripts\\arcgis\\build_distances.py
"""
import csv
import statistics
import urllib.request
from pathlib import Path
import arcpy

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
RAW, CLEAN = REPO / "data/raw", REPO / "data/clean"
GDB = HERE / "GGR444_Group10.gdb"
MTM10, WGS84 = arcpy.SpatialReference(2952), arcpy.SpatialReference(4326)
YEARS = range(2019, 2026)

TTC_RAW = RAW / "ttc_rapid_transit_stations_2026-11.csv"
TTC_DATED = CLEAN / "ttc_rapid_transit_stations_dated.csv"
SUBWAY_2019 = RAW / "ttc_subway_shapefile_wgs84_2019/TTC_SUBWAY_LINES_WGS84.shp"
CYCLING = RAW / "cycling_network_4326.geojson"
CYCLING_URL = ("https://ckan0.cf.opendata.inter.prod-toronto.ca/dataset/"
               "abbe5ee3-e249-4f86-a219-f0022eaddcc9/resource/023da9a2-8848-4e10-9cad-e7f9119cd874/"
               "download/cycling-network-4326.geojson")
OUT = CLEAN / "station_year_distances.csv"

# Line dates. open_date blank = open before 2019.
LINE_DATES = {"1": ("", ""), "2": ("", ""), "4": ("", ""), "3": ("", "2023-07-24"),
              "5": ("2026-02-08", ""), "6": ("2025-12-07", "")}
# Line 3 stations, from each station's Wikipedia article (accessed 2026-11-22)
LINE3 = [("Lawrence East Station", 43.75028, -79.27028),
         ("Ellesmere Station", 43.76694, -79.27639),
         ("Midland Station", 43.770417, -79.27194),
         ("Scarborough Centre Station", 43.77444, -79.25778),
         ("McCowan Station", 43.774917, -79.25167)]
LANE_TYPES = ("Bike Lane", "Cycle Track", "Bi-Directional Cycle Track", "Multi-Use Trail")
NOT_LANE = {"Multi-Use Trail - Entrance"}

arcpy.env.overwriteOutput = True
arcpy.env.workspace = str(GDB)
assert arcpy.Exists("bike_stations"), "Run build_layers.py first"


def full_years(open_date, close_date):
    """First and last calendar year the station was open for the whole year."""
    first = 0 if not open_date else int(open_date[:4]) + (open_date[5:] != "01-01")
    last = 9999 if not close_date else int(close_date[:4]) - (close_date[5:] != "12-31")
    return first, last


# 1. Dated transit stations
with open(TTC_RAW, encoding="utf-8") as f:
    rows = list(csv.DictReader(f))
kennedy = next(r for r in rows if r["line"] == "2" and r["station"] == "Kennedy Station")
extra = [{"line": "3", "station": "Kennedy Station", "lat": kennedy["lat"], "lon": kennedy["lon"],
          "n_platform_stops": ""}]
extra += [{"line": "3", "station": n, "lat": la, "lon": lo, "n_platform_stops": ""} for n, la, lo in LINE3]
for r in extra:
    r["source"] = "Line 3 (closed 2023); coordinates from Wikipedia, checked against 2019 TTC shapefile"
for r in rows:
    r["source"] = "TTC GTFS 2026-11"
rows += extra
for r in rows:
    r["open_date"], r["close_date"] = LINE_DATES[r["line"]]
    r["counts_from_year"], r["counts_to_year"] = full_years(r["open_date"], r["close_date"])
fields = ["line", "station", "lat", "lon", "n_platform_stops", "open_date", "close_date",
          "counts_from_year", "counts_to_year", "source"]
with open(TTC_DATED, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    w.writerows(rows)
print(f"{TTC_DATED.name}: {len(rows)} stations ({len(extra)} Line 3 rows added)")

arcpy.env.outputCoordinateSystem = MTM10
arcpy.management.XYTableToPoint(str(TTC_DATED), "transit_stations_dated", "lon", "lat",
                                coordinate_system=WGS84)

# Check the Line 3 points sit on the 2019 Scarborough RT line
arcpy.management.MakeFeatureLayer(str(SUBWAY_2019), "srt", "ROUTE_NAME LIKE 'LINE 3%'")
arcpy.management.MakeFeatureLayer("transit_stations_dated", "l3", "line = 3")
arcpy.analysis.Near("l3", "srt")
with arcpy.da.SearchCursor("l3", ["station", "NEAR_DIST"]) as cur:
    for name, d in cur:
        assert 0 <= d < 150, f"Line 3 {name} is {d:.0f} m from the 2019 SRT line"
arcpy.management.DeleteField("transit_stations_dated", ["NEAR_FID", "NEAR_DIST"])
print("Line 3 stations all within 150 m of the 2019 Scarborough RT line")

# 2. Cycling network
if not CYCLING.exists():
    urllib.request.urlretrieve(CYCLING_URL, CYCLING)
arcpy.env.outputCoordinateSystem = None  # import as-is, then Project
arcpy.env.outputZFlag = "Disabled"        # the GeoJSON carries Z values that break the import
arcpy.conversion.JSONToFeatures(str(CYCLING), "cycling_tmp", "POLYLINE")
arcpy.management.Project("cycling_tmp", "cycling_network", MTM10)
arcpy.env.outputCoordinateSystem = MTM10
arcpy.management.Delete("cycling_tmp")
arcpy.management.AddField("cycling_network", "is_lane", "SHORT")


def is_lane(t):
    t = (t or "").strip()
    return t.startswith(LANE_TYPES) and t not in NOT_LANE


n_lane = n_upgraded = 0
with arcpy.da.UpdateCursor("cycling_network",
                           ["INFRA_LOWORDER", "INFRA_HIGHORDER", "UPGRADED", "is_lane"]) as cur:
    for lo, hi, upg, _ in cur:
        lane = int(is_lane(lo) or is_lane(hi))
        n_lane += lane
        n_upgraded += lane and upg not in (None, 0, 1)
        cur.updateRow([lo, hi, upg, lane])
print(f"cycling_network: {arcpy.management.GetCount('cycling_network')[0]} segments, "
      f"{n_lane} count as lanes ({n_upgraded} of those were upgraded after install)")

# 3. Near, year by year
arcpy.management.CopyFeatures("bike_stations", "memory/st")
dist = {}  # (station_id, year) -> [lane, transit]
counts = {}
for y in YEARS:
    targets = {
        "lane": ("cycling_network", f"is_lane = 1 AND INSTALLED <= {y}"),
        "transit": ("transit_stations_dated", f"counts_from_year <= {y} AND counts_to_year >= {y}"),
    }
    for i, (kind, (fc, where)) in enumerate(targets.items()):
        arcpy.management.MakeFeatureLayer(fc, "tgt", where)
        counts[(y, kind)] = int(arcpy.management.GetCount("tgt")[0])
        arcpy.analysis.Near("memory/st", "tgt")
        with arcpy.da.SearchCursor("memory/st", ["station_id", "NEAR_DIST"]) as cur:
            for sid, d in cur:
                assert d >= 0, f"no {kind} target found for station {sid} in {y}"
                dist.setdefault((int(sid), y), [None, None])[i] = round(d, 1)
        arcpy.management.Delete("tgt")

# 4. Write one row per station-year with trips
with open(CLEAN / "station_year_measures.csv", encoding="utf-8") as f:
    keys = [(int(r["station_id"]), int(r["year"])) for r in csv.DictReader(f)]
with open(OUT, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["station_id", "year", "dist_lane_m", "dist_transit_m"])
    for k in sorted(keys):
        w.writerow([*k, *dist[k]])
print(f"{OUT.name}: {len(keys)} station-years")

for y in YEARS:
    ys = [dist[k] for k in keys if k[1] == y]
    print(f"{y}: {len(ys):4d} stations | {counts[(y, 'lane')]:4d} lane segments, median "
          f"{statistics.median(d[0] for d in ys):6.0f} m | {counts[(y, 'transit')]:3d} transit "
          f"stations, median {statistics.median(d[1] for d in ys):6.0f} m")
