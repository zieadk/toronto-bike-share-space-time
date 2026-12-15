"""Emerging Hot Spot Analysis on the monthly cubes (workflow step 7).

Cubes (built in ArcGIS Pro from station_month_2019_2025.csv into scripts/arcgis/cubes/; gitignored):
  cube_full_2019_2025.nc      324 stations open the whole period, 84 months (Jan 2019 - Dec 2025)
  station_month_2023_2025.nc  618 stations, 36 months (Jan 2023 - Dec 2025)
Variable: TRIPS_PER_ACTIVE_DAY_NONE_ZEROS (monthly trips per active day, empty bins filled with 0).

Settings: K nearest neighbours (8), neighbourhood time step 1, global window =
NEIGHBORHOOD_TIME_STEP. With the default (ENTIRE_CUBE) every station-month is compared with
all months at once, so winter is cold and summer hot everywhere and nearly every station
comes out "oscillating" or "sporadic". Comparing each month only with the same month across
the city removes that seasonality and leaves the spatial pattern.
Writes ehsa_full_2019_2025 and ehsa_2023_2025 to GGR444_Group10.gdb, each with the
station's zone (Downtown/Suburb) joined on, and data/clean/ehsa_by_zone.csv.

Run after build_zones.py, with ArcGIS Pro closed:
  "C:\\Program Files\\ArcGIS\\Pro\\bin\\Python\\Scripts\\propy.bat" scripts\\arcgis\\run_hotspots.py
Safe to re-run: outputs are overwritten.
"""
from pathlib import Path
import csv
import arcpy

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
GDB = HERE / "GGR444_Group10.gdb"
CUBES = HERE / "cubes"
VAR = "TRIPS_PER_ACTIVE_DAY_NONE_ZEROS"
WINDOW = "NEIGHBORHOOD_TIME_STEP"
RUNS = [("ehsa_full_2019_2025", CUBES / "cube_full_2019_2025.nc", 324),
        ("ehsa_2023_2025", CUBES / "station_month_2023_2025.nc", 618)]
OUT_CSV = REPO / "data/clean/ehsa_by_zone.csv"

arcpy.env.overwriteOutput = True
arcpy.env.workspace = str(GDB)
assert arcpy.Exists("former_municipalities"), "Run build_zones.py first"

rows = []
for name, cube, expected in RUNS:
    assert cube.exists(), f"Missing {cube}; build it in ArcGIS Pro first"
    raw = f"{name}_raw"
    print(f"Emerging Hot Spot Analysis: {cube.name}")
    arcpy.stpm.EmergingHotSpotAnalysis(
        str(cube), VAR, raw,
        neighborhood_time_step=1,
        conceptualization_of_spatial_relationships="K_NEAREST_NEIGHBORS",
        number_of_neighbors=8,
        define_global_window=WINDOW)

    # zone onto each station; CLOSEST catches the waterfront stations just past the shoreline
    arcpy.analysis.SpatialJoin(raw, "former_municipalities", name, "JOIN_ONE_TO_ONE", "KEEP_ALL",
                               match_option="CLOSEST")
    arcpy.management.Delete(raw)
    n = int(arcpy.management.GetCount(name)[0])
    assert n == expected, f"{name}: {n} locations, expected {expected}"
    assert arcpy.Describe(name).spatialReference.factoryCode == 2952

    counts = {}
    with arcpy.da.SearchCursor(name, ["zone", "PATTERN"]) as cur:
        for zone, pattern in cur:
            assert zone in ("Downtown", "Suburb"), f"{name}: station without a zone"
            counts.setdefault(zone, {}).setdefault(pattern, 0)
            counts[zone][pattern] += 1
    patterns = sorted({p for z in counts.values() for p in z})
    print(f"{name}: {n} stations")
    for zone in ("Downtown", "Suburb", "All"):
        zc = counts.get(zone, {}) if zone != "All" else {
            p: sum(counts[z].get(p, 0) for z in counts) for p in patterns}
        total = sum(zc.values())
        print(f"  {zone} ({total} stations)")
        for p in patterns:
            c = zc.get(p, 0)
            rows.append({"cube": name, "zone": zone, "pattern": p, "n_stations": c,
                         "pct_of_zone": round(100 * c / total, 1) if total else 0})
            if c:
                print(f"    {p:<32}{c:>5}  {100 * c / total:5.1f}%")

with open(OUT_CSV, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print("wrote", OUT_CSV)
