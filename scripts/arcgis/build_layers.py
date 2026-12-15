"""Create GGR444_Group10.gdb with bike_stations and ttc_stations (workflow step 1).

Run with ArcGIS Pro's Python, from anywhere:
  "C:\\Program Files\\ArcGIS\\Pro\\bin\\Python\\Scripts\\propy.bat" scripts\\arcgis\\build_layers.py
Safe to re-run: existing layers are overwritten.
"""
from pathlib import Path
import arcpy

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
GDB = HERE / "GGR444_Group10.gdb"
MTM10 = arcpy.SpatialReference(2952)
WGS84 = arcpy.SpatialReference(4326)

arcpy.env.overwriteOutput = True
arcpy.env.outputCoordinateSystem = MTM10
if not arcpy.Exists(str(GDB)):
    arcpy.management.CreateFileGDB(str(HERE), GDB.name)

layers = [
    # name, csv, x, y, coordinate system the csv is in, expected point count
    ("bike_stations", REPO / "data/clean/stations_2952.csv", "x_2952", "y_2952", MTM10, 1104),
    ("ttc_stations", REPO / "data/raw/ttc_rapid_transit_stations_2026-11.csv", "lon", "lat", WGS84, 117),
]
for name, csv, x, y, sr, expected in layers:
    out = str(GDB / name)
    arcpy.management.XYTableToPoint(str(csv), out, x, y, coordinate_system=sr)
    n = int(arcpy.management.GetCount(out)[0])
    assert n == expected, f"{name}: {n} points, expected {expected}"
    # outputCoordinateSystem projects the WGS84 TTC points to 2952 on the way in
    assert arcpy.Describe(out).spatialReference.factoryCode == 2952, f"{name} is not in EPSG:2952"
    print(f"{name}: {n} points in EPSG:2952")
