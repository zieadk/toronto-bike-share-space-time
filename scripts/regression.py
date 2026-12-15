"""Regression of station use on access, census and x-factors (workflow step 11).

Outcome: log_trips_per_active_day per station-year (station_year_rates.csv, short_year = 0 only).
Model 1 (base): log(dist_lane_m+1), log(dist_transit_m+1), log(POP_DENS_KM2),
                    log(MED_HH_INC_2020), suburb dummy, year dummies.
Model 2 (x-factors): Model 1 + n_stations_500m, log(n_attractions_500m+1), log(dist_green_m+1),
                    pct_bicycle, nia. pct_work_home was planned but has VIF > 5 (see below),
                    so it is only in "Model 2 + WFH", a sensitivity check.
OLS with standard errors clustered by station (each station appears up to 7 times).
Gaussian on the log rate, not Poisson: trip counts are heavily overdispersed (in 2024 the variance was about 9,400 times the mean).

Writes data/clean/regression_results.csv and data/clean/regression_vif.csv, and prints a
plain-English line per coefficient. Needs pandas + statsmodels; no arcpy, so it runs on the
Mac too:
  "C:\\Program Files\\ArcGIS\\Pro\\bin\\Python\\Scripts\\propy.bat" scripts\\regression.py
"""
from pathlib import Path
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from statsmodels.stats.outliers_influence import variance_inflation_factor

REPO = Path(__file__).resolve().parents[1]
CLEAN = REPO / "data/clean"

rates = pd.read_csv(CLEAN / "station_year_rates.csv")
dist = pd.read_csv(CLEAN / "station_year_distances.csv")
census = pd.read_csv(CLEAN / "bike_stations_census.csv")[
    ["station_id", "zone", "POP_DENS_KM2", "MED_HH_INC_2020"]]  # census columns only
factors = pd.read_csv(CLEAN / "station_factors.csv").drop(columns="zone")

df = (rates[rates.short_year == 0]
      .merge(dist, on=["station_id", "year"], how="left")
      .merge(census, on="station_id", how="left")
      .merge(factors, on=["station_id", "year"], how="left"))
need = ["log_trips_per_active_day", "dist_lane_m", "dist_transit_m", "POP_DENS_KM2", "MED_HH_INC_2020",
        "zone", "n_stations_500m", "n_attractions_500m", "dist_green_m", "pct_bicycle", "pct_work_home", "nia"]
bad = df[need].isna().sum()
assert bad.sum() == 0, bad[bad > 0]
assert (df.POP_DENS_KM2 > 0).all() and (df.MED_HH_INC_2020 > 0).all()

df["log_lane"] = np.log(df.dist_lane_m + 1)
df["log_transit"] = np.log(df.dist_transit_m + 1)
df["log_popdens"] = np.log(df.POP_DENS_KM2)
df["log_income"] = np.log(df.MED_HH_INC_2020)
df["suburb"] = (df.zone == "Suburb").astype(int)
df["log_attractions"] = np.log(df.n_attractions_500m + 1)
df["log_green"] = np.log(df.dist_green_m + 1)

M1 = ["log_lane", "log_transit", "log_popdens", "log_income", "suburb"]
X_FACTORS = ["n_stations_500m", "log_attractions", "log_green", "pct_bicycle", "pct_work_home", "nia"]
print(f"n = {len(df)} station-years, {df.station_id.nunique()} stations, years {df.year.min()}-{df.year.max()}")


# --- collinearity check -------------------------------------------------------------------
def vif_table(terms):
    X = df[terms].assign(const=1.0)
    return pd.DataFrame({"variable": terms,
                         "vif": [variance_inflation_factor(X.values, i) for i in range(len(terms))]}).round(2)


full = M1 + X_FACTORS
v_full = vif_table(full)
print("\nVIF, all candidate variables (above 5 is a warning, above 10 a problem):")
print(v_full.to_string(index=False))
print("\nCorrelations among them (|r| >= 0.6):")
corr = df[full].corr()
for i, a in enumerate(full):
    for b in full[i + 1:]:
        if abs(corr.loc[a, b]) >= 0.6:
            print(f"  {a} ~ {b}: r = {corr.loc[a, b]:.2f}")

# pct_work_home is the only variable over 5. It overlaps with suburb (r = -0.73) and with
# income, and it flips the income coefficient, so Model 2 leaves it out; "Model 2 + WFH"
# keeps it as a sensitivity check. n_stations_500m and log_attractions correlate at
# r = 0.82, but both VIFs stay under 5, so both stay in.
DROP = "pct_work_home"
assert v_full.set_index("variable").loc[DROP, "vif"] > 5
M2 = [t for t in full if t != DROP]
v2 = vif_table(M2)
assert (v2.vif < 5).all(), v2
print(f"\nDropped {DROP} (VIF {v_full.set_index('variable').loc[DROP, 'vif']}). VIF in Model 2: max {v2.vif.max()}")
vif = v_full.rename(columns={"vif": "vif_all_candidates"}).merge(
    v2.rename(columns={"vif": "vif_model2"}), on="variable", how="left")
vif.to_csv(CLEAN / "regression_vif.csv", index=False)


def fit(name, terms):
    f = "log_trips_per_active_day ~ " + " + ".join(terms) + " + C(year)"
    m = smf.ols(f, data=df).fit(cov_type="cluster", cov_kwds={"groups": df.station_id})
    ci = m.conf_int()
    out = pd.DataFrame({"model": name, "term": m.params.index, "coef": m.params.values,
                        "se_cluster": m.bse.values, "p": m.pvalues.values,
                        "ci_low": ci[0].values, "ci_high": ci[1].values})
    out["r2"], out["adj_r2"], out["n"] = m.rsquared, m.rsquared_adj, int(m.nobs)
    return m, out


m1, r1 = fit("Model 1", M1)
m2, r2 = fit("Model 2", M2)
m3, r3 = fit("Model 2 + WFH", full)
res = pd.concat([r1, r2, r3], ignore_index=True)


def plain(term, b):
    """One sentence in plain English for a coefficient on log(trips per active day)."""
    pct = lambda v: f"{v:+.1f}%"
    if term == "log_lane":
        return f"10% closer to a bike lane goes with {pct((0.9 ** b - 1) * 100)} trips per day."
    if term == "log_transit":
        return f"10% closer to a rapid transit station goes with {pct((0.9 ** b - 1) * 100)} trips per day."
    if term == "log_popdens":
        return f"10% higher population density goes with {pct((1.1 ** b - 1) * 100)} trips per day."
    if term == "log_income":
        return f"10% higher median household income goes with {pct((1.1 ** b - 1) * 100)} trips per day."
    if term == "suburb":
        return f"A suburban station has {pct((np.exp(b) - 1) * 100)} trips per day compared with a downtown one, other things equal."
    if term == "n_stations_500m":
        return f"Each extra Bike Share station within 500 m goes with {pct((np.exp(b) - 1) * 100)} trips per day."
    if term == "log_attractions":
        return (f"Going from 0 to 1 attraction within 500 m goes with {pct((2 ** b - 1) * 100)} trips per day "
                f"(1 to 3: {pct((2 ** b - 1) * 100)} again).")
    if term == "log_green":
        return f"10% closer to a park goes with {pct((0.9 ** b - 1) * 100)} trips per day."
    if term == "pct_bicycle":
        return f"Each extra percentage point of residents who cycle to work goes with {pct((np.exp(b) - 1) * 100)} trips per day."
    if term == "pct_work_home":
        return f"Each extra percentage point of residents working from home (2021) goes with {pct((np.exp(b) - 1) * 100)} trips per day."
    if term == "nia":
        return f"A station in a Neighbourhood Improvement Area has {pct((np.exp(b) - 1) * 100)} trips per day, other things equal."
    if term.startswith("C(year)"):
        y = term.split("T.")[1].rstrip("]")
        return f"{y} vs 2019, same stations and conditions: {pct((np.exp(b) - 1) * 100)} trips per day."
    return ""


res["plain_english"] = [plain(t, b) for t, b in zip(res.term, res.coef)]
res["sig"] = np.select([res.p < 0.001, res.p < 0.01, res.p < 0.05], ["***", "**", "*"], "")
res.round({"coef": 4, "se_cluster": 4, "p": 4, "ci_low": 4, "ci_high": 4, "r2": 4, "adj_r2": 4}).to_csv(
    CLEAN / "regression_results.csv", index=False)
print(f"\nwrote {CLEAN / 'regression_results.csv'}")

for name, m, r in (("Model 1", m1, r1), ("Model 2", m2, r2), ("Model 2 + WFH", m3, r3)):
    print(f"\n=== {name}: R2 = {m.rsquared:.3f}, adj R2 = {m.rsquared_adj:.3f}, n = {int(m.nobs)} ===")
    for _, row in res[res.model == name].iterrows():
        if row.term == "Intercept":
            continue
        print(f"  {row.term:<22}{row.coef:>8.3f} ({row.se_cluster:.3f}){row.sig:<4} {row.plain_english}")

s1 = m1.params["suburb"]; s2 = m2.params["suburb"]
print(f"\nKey comparison: suburb coefficient {s1:.3f} -> {s2:.3f} "
      f"({(np.exp(s1) - 1) * 100:+.0f}% -> {(np.exp(s2) - 1) * 100:+.0f}% trips per day); "
      f"R2 {m1.rsquared:.3f} -> {m2.rsquared:.3f}.")
if abs(s2) < abs(s1):
    print(f"The suburb gap shrinks by {(1 - abs(s2) / abs(s1)) * 100:.0f}% once the x-factors are added.")
