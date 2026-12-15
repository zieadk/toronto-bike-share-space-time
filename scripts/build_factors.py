"""Extra explanatory factors per station-year, the professor's "x-factors".

Writes data/clean/station_factors.csv, one row per station_id, year (same rows as
station_year_rates.csv):
  n_stations_500m     other Bike Share stations within 500 m active that year
                      (first_trip year <= year <= last_trip year), the network effect
  n_attractions_500m  Places of Interest and Toronto Attractions within 500 m (tourism)
  dist_green_m        distance to the nearest City park polygon (AREA_CLASS = 'Park')
  pct_bicycle, pct_transit, pct_car   share of commuters by main mode, 2021 census,
                      of the station's neighbourhood (car = driver + passenger)
  pct_work_home       worked at home / employed labour force by place-of-work status
  nia                 1 if the neighbourhood is a Neighbourhood Improvement Area (TSNS 2020)
  zone                Downtown / Suburb, for the summary only

Inputs in data/raw (downloaded from Toronto Open Data, never edited):
  places_of_interest_2952.geojson, green_spaces_2952.gpkg, neighbourhood_profiles_2021_158.xlsx
Census columns come from data/clean/bike_stations_census.csv.

Run with ArcGIS Pro's Python (arcpy for the park distances):
  "C:\\Program Files\\ArcGIS\\Pro\\bin\\Python\\Scripts\\propy.bat" scripts\\build_factors.py
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import arcpy

REPO = Path(__file__).resolve().parents[1]
RAW, CLEAN = REPO / "data/raw", REPO / "data/clean"
GDB = REPO / "scripts/arcgis/GGR444_Group10.gdb"
OUT = CLEAN / "station_factors.csv"
R = 500.0  # metres

arcpy.env.overwriteOutput = True

rates = pd.read_csv(CLEAN / "station_year_rates.csv")
stations = pd.read_csv(CLEAN / "stations_2952.csv")
census = pd.read_csv(CLEAN / "bike_stations_census.csv")
stations["y0"] = stations["first_trip"].str[:4].astype(int)
stations["y1"] = stations["last_trip"].str[:4].astype(int)
st = stations.set_index("station_id")
xy = st[["x_2952", "y_2952"]].to_numpy()
ids = st.index.to_numpy()

# --- 1. station density, matched to the year ---------------------------------------------
d = np.hypot(xy[:, None, 0] - xy[None, :, 0], xy[:, None, 1] - xy[None, :, 1])
near = (d <= R) & ~np.eye(len(ids), dtype=bool)
pos = {s: i for i, s in enumerate(ids)}
y0, y1 = st["y0"].to_numpy(), st["y1"].to_numpy()
rows = rates[["station_id", "year"]].copy()
rows["n_stations_500m"] = [
    int((near[pos[s]] & (y0 <= y) & (y1 >= y)).sum()) for s, y in zip(rows.station_id, rows.year)]

# --- 2. attractions within 500 m (current snapshot) ----------------------------------------
g = json.load(open(RAW / "places_of_interest_2952.geojson"))
att = np.array([f["geometry"]["coordinates"][0] for f in g["features"]])  # MultiPoint, one point each
assert len(att) == 178 and att[:, 0].min() > 200_000, "attractions not in EPSG:2952 as expected"
da = np.hypot(xy[:, None, 0] - att[None, :, 0], xy[:, None, 1] - att[None, :, 1])
st["n_attractions_500m"] = (da <= R).sum(axis=1)

# --- 3. distance to the nearest park (arcpy Near) ------------------------------------------
parks_src = str(RAW / "green_spaces_2952.gpkg" / "main.Green Spaces - 2952")
parks = "memory/parks"
arcpy.analysis.Select(parks_src, parks, "AREA_CLASS = 'Park'")
assert arcpy.Describe(parks_src).spatialReference.factoryCode == 2952
pts = "memory/stations"
arcpy.management.XYTableToPoint(str(CLEAN / "stations_2952.csv"), pts, "x_2952", "y_2952",
                                coordinate_system=arcpy.SpatialReference(2952))
arcpy.analysis.Near(pts, parks)
with arcpy.da.SearchCursor(pts, ["station_id", "NEAR_DIST"]) as cur:
    st["dist_green_m"] = pd.Series({s: round(dd, 1) for s, dd in cur})
assert (st["dist_green_m"] >= 0).all(), "a station found no park"

# --- 4. commuting habits, 2021 census neighbourhood profiles --------------------------------
x = pd.read_excel(RAW / "neighbourhood_profiles_2021_158.xlsx", header=None)
lab = x.iloc[:, 0].astype(str)
nb_num = x.iloc[1, 1:].astype(int).to_numpy()
assert len(set(nb_num)) == 158


def row(label, after=0):
    """First row at or after `after` whose label (stripped) equals `label`."""
    hits = [i for i in lab.index if i >= after and lab[i].strip() == label]
    assert hits, label
    return hits[0]


def vals(i):
    return pd.to_numeric(x.iloc[i, 1:], errors="coerce").to_numpy(dtype=float)


pow_tot = row("Total - Place of work status for the employed labour force aged 15 years and over - 25% sample data")
mode_tot = row("Total - Main mode of commuting for the employed labour force aged 15 years and over with a "
               "usual place of work or no fixed workplace address - 25% sample data")
nb = pd.DataFrame({
    "NBHD_ID": nb_num,
    "pct_work_home": vals(row("Worked at home", pow_tot)) / vals(pow_tot),
    "pct_car": vals(row("Car, truck or van", mode_tot)) / vals(mode_tot),
    "pct_transit": vals(row("Public transit", mode_tot)) / vals(mode_tot),
    "pct_bicycle": vals(row("Bicycle", mode_tot)) / vals(mode_tot),
})
nb.iloc[:, 1:] = (nb.iloc[:, 1:] * 100).round(2)  # percent
assert nb.notna().all().all() and (nb.iloc[:, 1:].to_numpy() <= 100).all()

c = census[["station_id", "NBHD_ID", "CLASSIF9", "zone"]].copy()
c["NBHD_ID"] = c["NBHD_ID"].astype(int)
missing = set(c.NBHD_ID) - set(nb.NBHD_ID)
assert not missing, f"station neighbourhoods not in the profiles: {missing}"
print(f"census: profiles cover all 158 neighbourhoods; stations sit in {c.NBHD_ID.nunique()} of them")
print("CLASSIF9 values:", c.CLASSIF9.value_counts().to_dict())
c["nia"] = (c["CLASSIF9"] == "Neighbourhood Improvement Area").astype(int)
c = c.merge(nb, on="NBHD_ID", how="left")

# --- assemble -------------------------------------------------------------------------------
out = (rows
       .merge(st[["n_attractions_500m", "dist_green_m"]], left_on="station_id", right_index=True, how="left")
       .merge(c.drop(columns=["CLASSIF9", "NBHD_ID"]), on="station_id", how="left"))
cols = ["station_id", "year", "zone", "n_stations_500m", "n_attractions_500m", "dist_green_m",
        "pct_bicycle", "pct_transit", "pct_car", "pct_work_home", "nia"]
out = out[cols]
assert len(out) == len(rates) == 5114, len(out)
assert not out.duplicated(["station_id", "year"]).any()
blanks = out.isna().sum()
assert blanks.sum() == 0, blanks[blanks > 0]
out.to_csv(OUT, index=False)
print(f"wrote {OUT} ({len(out)} station-years, no blanks)")

pd.set_option("display.width", 160)
print("\nMeans by zone (station-years):")
print(out.groupby("zone")[cols[3:]].mean().round(2).T)
print("\nMedians by zone:")
print(out.groupby("zone")[cols[3:]].median().round(2).T)
print("\nStations within 500 m by year and zone (mean):")
print(out.pivot_table(index="year", columns="zone", values="n_stations_500m", aggfunc="mean").round(1))
