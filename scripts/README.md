# Scripts

Run from the repository root, in this order. "Committed data" means the script runs from `data/clean/` with no download.

| Script | What it does | Needs |
|---|---|---|
| `preprocessing/preprocess_ridership.py` | Cleans the trip files, locates stations, aggregates | Raw trip files |
| `arcgis/build_layers.py`, `build_zones.py`, `build_distances.py` | Geodatabase, zones, per-year distances | ArcGIS Pro |
| `station_year_rates.py` | Trips per active day | Committed data |
| `build_factors.py` | Nearby stations, attractions, parks, census | Raw layers |
| `arcgis/run_hotspots.py` | Emerging Hot Spot Analysis | ArcGIS Pro, cubes |
| `build_labels_and_tsc.py data/clean <output folder>` | Commuter, leisure, mixed labels; hourly cube input | Committed data |
| `explain_labels_clusters.py` | Logits and factor profiles | ArcGIS Pro, cubes |
| `bike_lane_before_after.py`, `bike_lane_did.py` | Bike lane test (second is final) | ArcGIS Pro, Cycling Network |
| `regression.py` | Models 1 and 2 with station-clustered errors | Committed data |
| `arcgis/run_glr_2024.py` | 2024 model and Moran's I of residuals | ArcGIS Pro |
| `radius_sensitivity.py` | 300 m instead of 500 m | Raw layers |
| `xfactor_checks.py` | Descriptive checks | Committed data |
| `figures/summary_charts.py`, `figure7_bike_lane_ci.py` | Charts | Committed data |
| `figures/zones_map.py`, `ehsa_map.py`, `review_figures.py` | Maps | ArcGIS Pro |

The space-time cubes were made in ArcGIS Pro with Create Space Time Cube From Defined Locations, and the hourly clusters with Time Series Clustering. ArcGIS scripts run with ArcGIS Pro's own Python (`propy.bat`).
