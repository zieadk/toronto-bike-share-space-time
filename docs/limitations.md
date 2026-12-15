# Limitations in full

## Extra factors (`data/clean/station_factors.csv`)
- **Attractions and green spaces are current snapshots.** Places of Interest and Green Spaces from Toronto Open Data show what exists now, not what existed in each year from 2019 to 2025. A park or attraction that opened or closed during the period is counted as if it had always been there. The station count (`n_stations_500m`) does not have this problem, because it uses each station's first and last trip.
- **The attractions list is short and curated.** It has 178 points chosen by the City for visitors (performing arts, museums, landmarks, parks). Restaurants, shopping streets and events are not in it. Few suburban stations have any attraction within 500 m (mean 0.09), so the variable mostly separates parts of downtown.
- **Green space means City parks only** (`AREA_CLASS = 'Park'`). Ravines managed by the conservation authority, cemeteries and golf courses are left out. We did not measure distance to the waterfront.
- **The commuting data is from the 2021 census, taken in May 2021, during COVID.** "Worked at home" is very high (55% median for downtown stations' neighbourhoods), and mode shares are probably not typical of 2019 or 2024. We use one 2021 value for every year, so these variables explain differences between places, not changes over time.
- **The census describes where people live, not where they ride.** A downtown station is used mostly by people who live elsewhere, so the neighbourhood's commuting mix is only a rough stand-in for the riders'.
- **Neighbourhood values are shared by every station in the neighbourhood.** Stations in the same neighbourhood are not independent, which is one reason the regression clusters standard errors by station.

## Regression
- **`pct_work_home` was left out of Model 2.** Its VIF is 6.0 and it correlates at r = −0.73 with the suburb dummy. Including it flips the NIA and income coefficients, so it mostly re-measures income and location, and its May 2021 values are shaped by COVID. It is reported only as a sensitivity check ("Model 2 + WFH").
- **Station count and attractions overlap** (r = 0.82), although both VIFs are under 5. Read their effects together as "dense, central, visitor-heavy places", not as separate causes.
- **The residuals are spatially clustered** (2024 GLR, Moran's I = 0.31, p < 0.001), so the model is missing a spatial factor. The lakeshore in Etobicoke is under-predicted, which points to the waterfront trail. A geographically weighted model (MGWR) would be the next step.
- **This is association, not cause.** Stations were placed where demand was expected, so "more stations nearby → more trips" runs both ways.

## Ridership data
- **`casual_share` can't be compared across years** (62% casual in 2022 and 94% in 2023, vs 23–40% in the other years). In the raw files, every year has only two labels (`Annual Member`/`Casual Member` in 2019–23, `Member`/`Casual` in 2024–25), and the script reads both correctly. The jump is in the source counts themselves; for example, 5.35M of the 5.71M trips in the raw 2023 files are labelled `Casual Member`. The open data doesn't document why. Casual share is fine for comparing stations within one year. Across years, we use only 2019–21 and 2024–25, and 2025 (27%) matches the Parking Authority's own figure [12].

## Emerging Hot Spot Analysis
- **Global window changed from the default.** Each month is compared with the same month across the city (`NEIGHBORHOOD_TIME_STEP`), so the results describe relative position within each month, not absolute levels. The default (entire cube) is dominated by the winter/summer cycle.
- **The full 2019–2025 cube has only 12 suburban stations**, because few suburban stations existed in 2019. Suburban results come from the 2023–2025 cube.
- **Months with no trips are filled with 0.** All stations in the 2023–2025 cube had opened by March 2023, so this does not create false cold spots from stations that did not exist yet.

## Labels and hourly clustering
- **Labels are relative to each year's citywide median.** A label share is not a level: in 2020 more downtown station-years were "commuter" than in 2019, although rush-hour riding fell, because the median fell too. Use the absolute `commuter_index` for change over time.
- **"Mixed" joins two different cases**: stations above both medians (844 station-years) and below both (840).
- **The hourly profile pools 2019–2025 weekdays.** Older downtown stations mix pre- and post-COVID days; most suburban stations only have post-2022 days. The yearly labels are the check on this.
- **Number of clusters.** Two clusters score slightly better on silhouette (0.47 vs 0.30); three is kept because the third (evening) group is the leisure group. Four to six are no better than three.
- **The cube's trend z-scores run across hours of one day**, not years, so they are not reported.

## Bike lane before/after
- **Very few stations per event** (2–12 next to the lane), so per-event intervals are wide. The pooled estimate is the one to quote.
- **Install month unknown**, so the install year is skipped and the comparison is two years apart.
- **2020–21 events overlap COVID and ActiveTO**, which changed travel citywide at the same time. Events installed 2022+ give the same answer.
- **Spillover**: comparison stations 300 m–1 km away can use the new lane. A 1–3 km comparison ring gives the same pooled result.

## Definitions checked against research
- **Rush-hour windows (7–10 am, 4–7 pm) are narrower than the published ones.** The Toronto study uses 6–10 am and 2–6 pm (El-Assi et al. 2017) and the Montreal study 6–10 am and 3–7 pm (Faghih-Imani et al. 2014). On pooled weekday profiles, our index agrees with the Montreal version for 92% of stations and with the Toronto version for 85% (above or below the median). It was not recomputed per year with their windows, because that needs the raw trip files.
- **The 500 m radius** for nearby stations and attractions sits inside the published range (300 m to ½ mile). Recounting at 300 m keeps every factor's direction and significance; only the suburb term in the leisure model moves (from p = 0.24 to p = 0.10). 500 m fits better (R² 0.66 vs 0.63). See `data/clean/radius_sensitivity.csv`.
- **The NIA → leisure result contradicts Philadelphia**, where trips from lower-income areas were mostly commutes (Caspi & Noland 2019). 81% of Toronto's NIA stations with Bike Share are suburban, so this may be a location effect the model does not fully remove. Not explained.
- **"Homes" and "workplaces" for the 8 am and 5 pm clusters are an interpretation** of departure times, not tested against land use or job counts.
- **The only Toronto-specific study we cite is from Bike Share Toronto's early years** (El-Assi et al. 2017: 80 stations, all downtown). Its findings may not carry over to today's 1,000-station system with suburban coverage.
