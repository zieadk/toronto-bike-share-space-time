# Where and When Toronto Rides: Bike Share Demand in Space and Time, 2019–2025

**[Interactive project page](https://zieadkaddoura.dev/projects/bike-share/)** · [zieadkaddoura.dev](https://zieadkaddoura.dev)

How does Bike Share Toronto use differ between downtown and the suburbs, and what explains the gap? From **33.9 million trips at 1,104 stations**, suburban stations make up a third of the network but **3.7% of trips**. Nearby stations, attractions, parks, cycling habits and neighbourhood need account for about half of the gap (on the log scale). New bike lanes showed **no detectable effect** on nearby stations.

<p align="center">
  <img src="figures/ehsa_2023_2025.png" width="820" alt="Map of Toronto Bike Share stations by emerging hot spot category, 2023 to 2025: hot spots cluster in the downtown core and cold spots ring the suburbs">
  <br><sub>Emerging Hot Spot Analysis, 618 stations over 36 months. Each month is compared with the same month citywide.</sub>
</p>

## Research

**Question.** Do suburban stations follow the same space-time demand patterns as downtown ones, and how much of the difference do bike lanes and other local factors explain?

**The gap.** The main station-level study of Toronto ([El-Assi et al. 2017](https://doi.org/10.1007/s11116-015-9669-z)) covers the early system: 80 stations, all downtown. The network has since passed 1,000 stations and reached the suburbs.

| What the literature shows | What it decided here |
|---|---|
| Nearby stations, transit and cycling facilities raise use in Toronto and [Montreal](https://doi.org/10.1016/j.jtrangeo.2014.01.013) | Distance to lanes and transit, and station count, are in the regression |
| Most use comes from within 300 m of a station ([Kabra et al. 2020](https://doi.org/10.1287/mnsc.2019.3407)) | 300 m treatment zone, and a 300 m check on the 500 m factors |
| Rush-hour and weekend indices separate commuting from leisure ([Miranda-Moreno et al. 2013](https://trec.pdx.edu/sites/default/files/Miranda-Moreno2013Patterns.pdf)) | Commuter, leisure and mixed labels |
| Hourly usage shape reveals what an area is for ([Côme & Oukhellou 2014](https://doi.org/10.1145/2560188)) | Time series clustering of hourly profiles |

More studies, including one that disagrees with our results, are in [`docs/literature.md`](docs/literature.md).

## Data

Every Bike Share trip from 2019 to 2025 (34.0 million read, 99.7% kept), plus bike lanes, rapid transit, parks, attractions and the 2021 Census, all from Toronto Open Data. Sources and file descriptions are in [`data/README.md`](data/README.md). The measure is trips per **active day**, so stations that opened mid-year do not look under-used.

## Methods

- **Space-time hot spots.** Getis-Ord Gi* with a Mann-Kendall trend test shows where use is high and whether that is strengthening.
- **Regression.** OLS on log trips per active day, 5,056 station-years, with year dummies. Standard errors are clustered by station, because each station appears up to seven times. A log-linear model was used because the counts are far too overdispersed for Poisson.
- **Bike lane test.** Difference-in-differences around seven lane installations: stations within 300 m against stations 300 m to 1 km away, pooled with event dummies.
- **Daily rhythm.** Time series clustering of 876 hourly profiles, and commuter or leisure labels from rush-hour and weekend shares.

## Results

| Effect on trips per active day | Estimate | 95% CI |
|---|---|---|
| Suburban station, transport access and census only (R² 0.54) | −83.6% | −86.1 to −80.5 |
| Suburban station, all factors (R² 0.66) | −56.7% | −64.2 to −47.6 |
| Each extra station within 500 m | +3.6% | +2.4 to +4.9 |
| Neighbourhood Improvement Area | −29.8% | −42.0 to −15.0 |
| **New bike lane within 300 m (pooled)** | **−4.8%** | **−16.1 to +8.0** (p = 0.44) |

- **Hot spots.** 76% of suburban stations are persistent cold spots, and none is a hot spot of any kind.
- **Rhythm.** 57% of suburban station-years are leisure-type, against 27% downtown.

<p align="center">
  <img src="figures/regression_coefficients.png" width="620" alt="Regression effects with 95 percent confidence intervals for two models; the suburban gap shrinks from minus 84 to minus 57 percent">
</p>
<p align="center">
  <img src="figures/bike_lane_effects_ci.png" width="560" alt="Bike lane effects for seven installations and two pooled estimates; the pooled intervals all include zero">
</p>

## Limitations

- **Association, not cause.** Stations are placed where demand is expected.
- **Spatial dependence remains.** In the 2024 cross-section, residuals are clustered (Moran's I = 0.31, p < 0.001), so station-clustered errors are probably too narrow. A spatial or geographically weighted model is the next step.
- **The suburban gap depends on specification.** Adding work-from-home share cuts it to −21%, but that variable is collinear with location and was measured in May 2021.
- **The bike lane test has low power.** Each event has 2 to 12 treated stations, and the interval does not rule out moderate effects. Two single events have intervals that exclude zero, in opposite directions.

More detail is in [`docs/limitations.md`](docs/limitations.md).

## Team and contributions

Ziead Kaddoura (group leader), Hamza Alkhatib, Jasper Young, Muhammad Hasan and Adam El-Falou. GGR444 Space-Time Data Analysis, University of Toronto Mississauga, Fall 2026.

**My contribution (Ziead Kaddoura):**
- Reviewed studies on bike share demand and the built environment to frame the question and choose the explanatory variables.
- Led the group and built the ArcGIS project and the downtown/suburb zones.
- Ran the Emerging Hot Spot Analysis.
- Built the regression and its extra factors, and the per-year distances to lanes and transit with Muhammad.
- Packaged the data and code.

Hamza Alkhatib cleaned the trips, built the space-time cubes, and made the station labels, hourly clusters and first bike lane test. Jasper Young prepared the bike lane corridors. Muhammad Hasan prepared the transit, census and boundary layers. Adam El-Falou handled the references and background. This is a cleaned snapshot of a private group repository. Claude (Anthropic) helped write the scripts; the group chose the methods and checked the outputs.

## Reproduce

With [uv](https://docs.astral.sh/uv/) installed, this rebuilds the regression and charts from the committed tables:

```bash
uv run --with pandas --with statsmodels python scripts/regression.py
uv run --with pandas --with matplotlib python scripts/figures/summary_charts.py
uv run --with pandas --with matplotlib python scripts/figures/figure7_bike_lane_ci.py data/clean figures/bike_lane_effects_ci.png
```

The hot spot, distance and bike lane scripts need ArcGIS Pro. See [`scripts/README.md`](scripts/README.md).
