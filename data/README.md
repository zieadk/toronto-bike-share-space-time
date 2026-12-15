# Data

The raw trip files (34,025,231 rows, several GB) are not stored here. `data/clean/` holds tables aggregated to station level. They contain no trip-level or rider-level records.

## Sources

| Data | Used for | Source |
|---|---|---|
| Bike Share Toronto ridership, 2019–2025 | Trips per station | [Toronto Open Data](https://open.toronto.ca/dataset/bike-share-toronto-ridership-data/) |
| Station feed (GBFS), current and Internet Archive copies | Station locations | [Bike Share Toronto feed](https://tor.publicbikesystem.net/customer/gbfs/v2/en/station_information) |
| Cycling Network | Distance to bike lanes, install year | [Toronto Open Data](https://open.toronto.ca/dataset/cycling-network/) |
| TTC Routes and Schedules | Rapid transit stations | [Toronto Open Data](https://open.toronto.ca/dataset/ttc-routes-and-schedules/) |
| Neighbourhood Profiles, 2021 Census, 158 neighbourhoods | Density, income, commuting | [Toronto Open Data](https://open.toronto.ca/dataset/neighbourhood-profiles/) |
| Former Municipality Boundaries | Downtown and suburb zones | [Toronto Open Data](https://open.toronto.ca/dataset/former-municipality-boundaries/) |
| Places of Interest, Green Spaces | Attractions and parks | [Places](https://open.toronto.ca/dataset/places-of-interest-and-toronto-attractions/), [Green Spaces](https://open.toronto.ca/dataset/green-spaces/) |

Contains information licensed under the Open Government Licence – Toronto.

All x/y columns are in metres, NAD83(CSRS) / MTM zone 10 (EPSG:2952). "Downtown" is the former City of Toronto. "Suburb" is Etobicoke, North York, Scarborough, York and East York.

**Trips per active day** = trips starting at a station divided by the days it was active. Months with no trips add no active days, so stations that opened mid-year do not look under-used. A bike lane or transit station counts only in the years it existed.

## Files in `clean/`

| File | Rows | Contents |
|---|---|---|
| `preprocessing_report.txt` | | Trips read, dropped and kept |
| `stations_2952.csv` | 1,104 | Station location, capacity, first and last trip |
| `bike_stations_census.csv` | 1,104 | Stations with zone, neighbourhood, density and income |
| `station_month_2019_2025.csv` | 55,468 | Monthly trips. Input to the monthly space-time cubes |
| `station_year_rates.csv` | 5,114 | Trips per active day and its log (the regression outcome) |
| `station_year_distances.csv` | 5,114 | Distance to the nearest lane and rapid transit station that year |
| `station_factors.csv` | 5,114 | Nearby stations, attractions, parks, commuting mix, improvement areas |
| `station_year_measures.csv`, `station_year_labels.csv`, `station_labels.csv`, `labels_summary.txt` | | Rush-hour and weekend shares, and the commuter, leisure or mixed label |
| `station_weekday_hour_profile.csv`, `station_dayofweek_profile.csv` | 1,100 / 1,104 | Share of trips by hour and by day of week |
| `tsc_hour_profile.csv`, `station_hour_clusters.csv` | 21,024 / 876 | Hourly cube input and the cluster of each station |
| `ehsa_by_zone.csv` | 72 | Emerging Hot Spot categories by zone |
| `regression_results.csv`, `regression_vif.csv`, `radius_sensitivity.csv` | | Regression coefficients, variance inflation factors, 300 m vs 500 m check |
| `label_logit_results.csv`, `cluster_label_factor_profile.csv`, `xfactor_checks.csv` | | What goes with each label and cluster |
| `bike_lane_did_stations.csv`, `_events.csv`, `_pooled.csv` | | Bike lane before/after test. Use these |
| `bike_lane_before_after*.csv` | | First version of that test, superseded |
| `bike_lane_corridors/` | | Bloor, University and Yonge lane segments with install year |
| `ttc_rapid_transit_stations_dated.csv` | 123 | Rapid transit stations and the years each counts |

`casual_share` is not comparable for 2022 and 2023, when the source files label most trips casual.
