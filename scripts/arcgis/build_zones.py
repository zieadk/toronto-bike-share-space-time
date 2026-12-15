"""Downtown/suburb zones (workflow step 5).

Downloads Former Municipality Boundaries from Toronto Open Data (if not already in
data/raw), loads it into GGR444_Group10.gdb as former_municipalities in EPSG:2952,
adds a zone field (Downtown = former City of Toronto, Suburb = the other five),
spatially joins it onto bike_stations as bike_stations_zones, and prints station
counts and 2019-2025 trips per zone.

Run after build_layers.py, with ArcGIS Pro closed:
  "C:\\Program Files\\ArcGIS\\Pro\\bin\\Python\\Scripts\\propy.bat" scripts\\arcgis\\build_zones.py
Safe to re-run: existing layers are overwritten.
"""
from pathlib import Path
import urllib.request
import arcpy

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
GDB = HERE / "GGR444_Group10.gdb"
RAW = REPO / "data/raw/former_municipality_boundaries_4326.geojson"
URL = ("https://ckan0.cf.opendata.inter.prod-toronto.ca/dataset/"
       "833937f6-e190-49a2-9835-80137cf88c41/resource/4eadc3a3-bafa-44cf-a43f-f99a7fa98eb4/"
       "download/former-municipality-boundaries-data-4326.geojson")
MTM10 = arcpy.SpatialReference(2952)
SUBURBS = {"ETOBICOKE", "NORTH YORK", "SCARBOROUGH", "YORK", "EAST YORK"}

arcpy.env.overwriteOutput = True
arcpy.env.workspace = str(GDB)
assert arcpy.Exists("bike_stations"), "Run build_layers.py first"

# 1. Download (raw files are never edited, only added)
if not RAW.exists():
    print(f"Downloading {RAW.name}")
    urllib.request.urlretrieve(URL, RAW)

# 2. Load and project to 2952
tmp = "fmb_4326_tmp"  # in the gdb; Project refuses memory/ inputs
arcpy.conversion.JSONToFeatures(str(RAW), tmp, "POLYGON")
arcpy.management.Project(tmp, "former_municipalities", MTM10)
arcpy.management.Delete(tmp)

# 3. Zone field
arcpy.management.AddField("former_municipalities", "zone", "TEXT", field_length=10)
names = set()
with arcpy.da.UpdateCursor("former_municipalities", ["AREA_NAME", "zone"]) as cur:
    for name, _ in cur:
        names.add(name)
        cur.updateRow([name, "Suburb" if name in SUBURBS else "Downtown"])
assert names == SUBURBS | {"TORONTO"}, f"Unexpected municipalities: {sorted(names)}"

# 4. Spatial join. CLOSEST puts the few stations just past the shoreline polygon
#    (waterfront, islands) into the nearest municipality; dist_m records how far off.
arcpy.analysis.SpatialJoin(
    "bike_stations", "former_municipalities", "bike_stations_zones",
    "JOIN_ONE_TO_ONE", "KEEP_ALL", match_option="CLOSEST", distance_field_name="dist_m")
fields = [f.name for f in arcpy.ListFields("bike_stations_zones")]
drop = [f for f in fields if f.upper() in {"JOIN_COUNT", "TARGET_FID", "_ID", "AREA_ID", "DATE_EFFECTIVE",
                                           "AREA_ATTR_ID", "PARENT_AREA_ID", "AREA_SHORT_CODE",
                                           "AREA_LONG_CODE", "AREA_DESC", "OBJECTID_1"}]
if drop:
    arcpy.management.DeleteField("bike_stations_zones", drop)

# 5. Summary
stats = {}
outside = []
with arcpy.da.SearchCursor("bike_stations_zones",
                           ["zone", "AREA_NAME", "trips_2019_2025", "dist_m", "station_id"]) as cur:
    for zone, area, trips, dist, sid in cur:
        z = stats.setdefault(zone, {"stations": 0, "trips": 0, "areas": {}})
        z["stations"] += 1
        z["trips"] += trips or 0
        z["areas"][area] = z["areas"].get(area, 0) + 1
        if dist and dist > 0:
            outside.append((sid, area, round(dist)))

assert sum(z["stations"] for z in stats.values()) == 1104
assert all(z is not None for z in stats), "Some stations got no zone"
total = sum(z["trips"] for z in stats.values())
print("bike_stations_zones: 1104 stations in EPSG:2952")
for zone in ("Downtown", "Suburb"):
    z = stats[zone]
    print(f"{zone}: {z['stations']} stations, {z['trips']:,} trips "
          f"({z['trips'] / total:.1%} of trips)  by municipality: {z['areas']}")
print(f"Stations outside every polygon, assigned to the nearest: {len(outside)}")
for sid, area, d in sorted(outside, key=lambda r: -r[2]):
    print(f"   station {sid}: {d} m from {area}")
