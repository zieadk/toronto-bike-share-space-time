"""Charts. pandas + matplotlib only, no arcpy.

Writes to figures/:
  trips_per_year_by_zone.png        total trips per year, Downtown and Suburb (COVID dip and recovery)
  commuter_index_by_year.png        rush-hour share by year and zone (did COVID flatten the peaks?)
  weekday_hour_profile.png          average weekday trips by hour, Downtown vs Suburb
  regression_coefficients.png       Model 1 vs Model 2 effects on trips per day, with 95% CIs
  business_trips_per_station.png    trips per station per day, and the suburbs' share of stations vs trips
  attractions_vs_casual_share.png   casual share by number of attractions nearby (tourism check)

Run after regression.py and xfactor_checks.py:
  "C:\\Program Files\\ArcGIS\\Pro\\bin\\Python\\Scripts\\propy.bat" scripts\\figures\\summary_charts.py

Colours were checked with the dataviz palette validator (lightness, chroma, colour-blind
separation, contrast): Downtown #008A7E / Suburb #D9661A, Model 1 #B07F00 / Model 2 #3A5BA8.
"""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

REPO = Path(__file__).resolve().parents[2]
CLEAN, OUT = REPO / "data/clean", REPO / "figures"
ZC = {"Downtown": "#008A7E", "Suburb": "#D9661A"}
MC = {"Model 1": "#B07F00", "Model 2": "#3A5BA8"}
INK, MUTED, GRID, BAND = "#1D2B2A", "#5F6E6C", "#E3E8E7", "#F1F3F3"
SOURCE = "Bike Share Toronto ridership 2019\u20132025; City of Toronto Open Data"

plt.rcParams.update({
    "font.size": 10, "text.color": INK, "axes.labelcolor": MUTED, "axes.edgecolor": GRID,
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "legend.frameon": False, "figure.facecolor": "white", "axes.facecolor": "white"})

zone = pd.read_csv(CLEAN / "bike_stations_census.csv")[["station_id", "zone"]]
rates = pd.read_csv(CLEAN / "station_year_rates.csv").merge(zone, on="station_id")
xf = pd.read_csv(CLEAN / "xfactor_checks.csv")
YEARS = list(range(2019, 2026))


def finish(fig, ax_or_axes, title, subtitle, name, note=SOURCE):
    fig.suptitle(title, x=0.01, y=0.99, ha="left", va="top", fontsize=14, fontweight="bold", color=INK)
    fig.text(0.01, 0.925, subtitle, ha="left", va="top", fontsize=10, color=MUTED)
    fig.text(0.01, 0.01, note, ha="left", va="bottom", fontsize=7.5, color=MUTED)
    fig.tight_layout(rect=(0, 0.04, 1, 0.9))
    fig.savefig(OUT / name, dpi=200, facecolor="white")
    plt.close(fig)
    print("wrote", OUT / name)


def covid_band(ax):
    ax.axvspan(2019.5, 2021.5, color=BAND, zorder=0, lw=0)
    ax.text(2020.5, ax.get_ylim()[1], "COVID\n2020\u201321", ha="center", va="top", fontsize=8, color=MUTED)


def end_label(ax, x, y, text, color):
    ax.annotate(text, (x, y), xytext=(8, 0), textcoords="offset points", va="center",
                fontsize=9.5, color=INK, fontweight="bold")
    ax.plot([x], [y], "o", ms=7, color=color, mec="white", mew=1.5, zorder=4)


# 1. Trips per year (small multiples: the suburbs are ~4% of trips, so each panel gets its own scale)
t = rates.groupby(["zone", "year"]).trips.sum().unstack(0) / 1e6
fig, axes = plt.subplots(1, 2, figsize=(10, 5.4))
for ax, z in zip(axes, ("Downtown", "Suburb")):
    ax.plot(t.index, t[z], color=ZC[z], lw=2.2, marker="o", ms=6, mec="white", mew=1.2)
    ax.set_ylim(0, t[z].max() * 1.22)
    covid_band(ax)
    ax.set_title(z, loc="left", fontsize=11, fontweight="bold", color=ZC[z])
    ax.set_xticks(YEARS)
    ax.set_ylabel("Trips (millions)")
    for y in (2019, 2020, 2025):
        v = t.loc[y, z]
        txt = f"{v:.2f}M" if z == "Downtown" else f"{v * 1000:.0f}k"
        ax.annotate(txt, (y, v), xytext=(-10 if y == 2019 else 0, 9), textcoords="offset points",
                    ha="center", fontsize=8.5, color=INK)
finish(fig, axes, "Bike Share kept growing through COVID",
       "Trips started at stations in each zone per year. Each panel has its own scale; the suburbs carry about 4% of trips.",
       "trips_per_year_by_zone.png")

# 2. Commuter index by year
ci = xf[(xf.check == "covid") & (xf.metric == "commuter_index_trip_weighted") & (xf.zone != "All")]
ci = ci.assign(year=ci.period.astype(int)).pivot(index="year", columns="zone", values="value")
fig, ax = plt.subplots(figsize=(10, 5.4))
for z in ("Downtown", "Suburb"):
    ax.plot(ci.index, ci[z], color=ZC[z], lw=2.2, marker="o", ms=6, mec="white", mew=1.2, label=z)
    end_label(ax, 2025, ci.loc[2025, z], z, ZC[z])
ax.set_ylim(0.3, 0.56)
covid_band(ax)
ax.set_xticks(YEARS); ax.set_xlim(2018.7, 2025.9)
ax.set_ylabel("Commuter index (share of trips in weekday rush hours)")
for z, dy in (("Downtown", 10), ("Suburb", -16)):
    ax.annotate(f"{ci.loc[2019, z]:.2f}", (2019, ci.loc[2019, z]), xytext=(0, dy), textcoords="offset points",
                ha="center", fontsize=8.5, color=INK)
    ax.annotate(f"{ci.loc[2020, z]:.2f}", (2020, ci.loc[2020, z]), xytext=(0, dy), textcoords="offset points",
                ha="center", fontsize=8.5, color=INK)
ax.legend(loc="lower right")
finish(fig, ax, "COVID flattened the rush-hour peaks, and they have not fully come back",
       "Trip-weighted commuter index by year. Downtown and suburban stations fell by about the same amount.",
       "commuter_index_by_year.png")

# 3. Weekday hourly profile, weighted by each station's trips
prof = pd.read_csv(CLEAN / "station_weekday_hour_profile.csv")
w = pd.read_csv(CLEAN / "stations_2952.csv")[["station_id", "trips_2019_2025"]]
prof = prof.merge(w, on="station_id").merge(zone, on="station_id")
hrs = [f"h{h:02d}" for h in range(24)]
fig, ax = plt.subplots(figsize=(10, 5.4))
peaks = {}
for z in ("Downtown", "Suburb"):
    g = prof[prof.zone == z]
    p = (g[hrs].mul(g.trips_2019_2025, axis=0).sum() / g.trips_2019_2025.sum()) * 100
    ax.plot(range(24), p.values, color=ZC[z], lw=2.2, label=z)
    peaks[z] = p.values
ax.set_ylim(0, 13)
ax.axvspan(6.5, 9.5, color=BAND, zorder=0, lw=0); ax.axvspan(15.5, 18.5, color=BAND, zorder=0, lw=0)
ax.text(8, 12.8, "AM rush", ha="center", va="top", fontsize=8, color=MUTED)
ax.text(17, 12.8, "PM rush", ha="center", va="top", fontsize=8, color=MUTED)
for z in ("Downtown", "Suburb"):
    h = 8
    ax.annotate(f"{z}: {peaks[z][h]:.1f}% at 8 am", (h, peaks[z][h]), xytext=(-12, 6 if z == "Downtown" else -14),
                textcoords="offset points", ha="right", fontsize=8.5, color=INK)
ax.set_xticks(range(0, 24, 2)); ax.set_xticklabels([f"{h}:00" for h in range(0, 24, 2)])
ax.set_xlim(0, 23)
ax.set_ylabel("Share of a station's weekday trips (%)")
ax.legend(loc="upper left")
finish(fig, ax, "Downtown stations follow the workday; suburban ones peak later",
       "Average weekday trips by hour of departure, 2019\u20132025, weighted by station trips.",
       "weekday_hour_profile.png")

# 4. Regression: Model 1 vs Model 2 as % change in trips per day
reg = pd.read_csv(CLEAN / "regression_results.csv")
reg = reg[reg.model.isin(["Model 1", "Model 2"])]
TERMS = [  # term, label, transform from a coefficient to % change for the stated unit
    ("suburb", "Suburban station (vs downtown)", lambda b: np.exp(b) - 1),
    ("log_lane", "10% closer to a bike lane", lambda b: 0.9 ** b - 1),
    ("log_transit", "10% closer to rapid transit", lambda b: 0.9 ** b - 1),
    ("log_popdens", "10% higher population density", lambda b: 1.1 ** b - 1),
    ("log_income", "10% higher median income", lambda b: 1.1 ** b - 1),
    ("n_stations_500m", "+1 Bike Share station within 500 m", lambda b: np.exp(b) - 1),
    ("log_attractions", "0 \u2192 1 attraction within 500 m", lambda b: 2 ** b - 1),
    ("log_green", "10% closer to a park", lambda b: 0.9 ** b - 1),
    ("pct_bicycle", "+1 point of residents who cycle to work", lambda b: np.exp(b) - 1),
    ("nia", "Neighbourhood Improvement Area", lambda b: np.exp(b) - 1),
]
fig, ax = plt.subplots(figsize=(10, 6.2))
ypos = np.arange(len(TERMS))[::-1]
for (term, label, f), y in zip(TERMS, ypos):
    for m, dy in (("Model 1", 0.17), ("Model 2", -0.17)):
        r = reg[(reg.model == m) & (reg.term == term)]
        if r.empty:
            continue
        r = r.iloc[0]
        e, lo, hi = (f(v) * 100 for v in (r.coef, r.ci_low, r.ci_high))
        lo, hi = min(lo, hi), max(lo, hi)
        ax.plot([lo, hi], [y + dy] * 2, color=MC[m], lw=2, solid_capstyle="round")
        ax.plot([e], [y + dy], "o", ms=8, color=MC[m], mec="white", mew=1.5, zorder=3)
        if term == "suburb":
            ax.annotate(f"{e:.0f}%", (e, y + dy), xytext=(0, 8), textcoords="offset points", ha="center",
                        fontsize=9, fontweight="bold", color=INK)
ax.axvline(0, color=MUTED, lw=1)
ax.set_yticks(ypos); ax.set_yticklabels([t[1] for t in TERMS], fontsize=9.5, color=INK)
ax.grid(axis="y", visible=False)
ax.set_xlabel("Change in trips per active day (%), with 95% confidence interval")
ax.set_xlim(-100, 45)
r2 = reg.groupby("model").r2.first()
ax.plot([], [], "o-", color=MC["Model 1"], lw=2, label=f"Model 1: access + census (R\u00b2 {r2['Model 1']:.2f})")
ax.plot([], [], "o-", color=MC["Model 2"], lw=2, label=f"Model 2: + x-factors (R\u00b2 {r2['Model 2']:.2f})")
ax.legend(loc="upper right", fontsize=9)
finish(fig, ax, "Real-world factors explain about half of the suburban gap",
       "OLS on log(trips per active day), 5,056 station-years, year dummies, SEs clustered by station.",
       "regression_coefficients.png",
       SOURCE + "; 2021 Census. Model 2 adds nearby stations, attractions, parks, cycling commuters and NIA status.")

# 5. Business: trips per station per day, and suburbs' share of stations vs trips
b = xf[xf.check == "business"].assign(year=lambda d: d.period.astype(int))
tps = b[(b.metric == "trips_per_station_per_active_day") & (b.zone != "All")].pivot(index="year", columns="zone", values="value")
share = b[b.metric.isin(["pct_of_stations", "pct_of_trips"])].pivot(index="year", columns="metric", values="value")
fig, axes = plt.subplots(1, 2, figsize=(10, 5.4))
ax = axes[0]
for z in ("Downtown", "Suburb"):
    ax.plot(tps.index, tps[z], color=ZC[z], lw=2.2, marker="o", ms=6, mec="white", mew=1.2)
    end_label(ax, 2025, tps.loc[2025, z], f"{tps.loc[2025, z]:.1f}", ZC[z])
    ax.annotate(f"{z} {tps.loc[2019, z]:.1f}", (2019, tps.loc[2019, z]), xytext=(4, 10 if z == "Downtown" else -16),
                textcoords="offset points", ha="left", fontsize=8.5, color=INK)
ax.set_ylim(0, 38); ax.set_xticks(YEARS); ax.set_xticklabels([str(y)[2:] if y > 2019 else "2019" for y in YEARS])
ax.set_xlim(2018.6, 2025.9)
ax.set_title("Trips per station per active day", loc="left", fontsize=10.5, fontweight="bold", color=INK)
ax = axes[1]
SC = {"pct_of_stations": ("Share of all stations", "#D9661A", "-"), "pct_of_trips": ("Share of all trips", "#D9661A", "--")}
for col, (lab, c, ls) in SC.items():
    ax.plot(share.index, share[col], color=c, lw=2.2, ls=ls, marker="o", ms=6, mec="white", mew=1.2, label=lab)
    ax.annotate(f"{share.loc[2025, col]:.0f}%", (2025, share.loc[2025, col]), xytext=(8, 0),
                textcoords="offset points", va="center", fontsize=9.5, fontweight="bold", color=INK)
ax.set_ylim(0, 40); ax.set_xticks(YEARS); ax.set_xticklabels([str(y)[2:] if y > 2019 else "2019" for y in YEARS])
ax.set_xlim(2018.6, 2025.9)
ax.set_ylabel("%")
ax.set_title("Suburban stations: share of the network", loc="left", fontsize=10.5, fontweight="bold", color=INK)
ax.legend(loc="upper left", fontsize=9)
finish(fig, axes, "Suburban stations are multiplying faster than suburban trips",
       "Suburbs went from 4.5% to 36% of stations (2019\u20132025) but only from 2% to 4% of trips.",
       "business_trips_per_station.png")

# 6. Tourism: casual share by attractions nearby (2022-23 left out: casual_share is unreliable there)
tour = xf[(xf.check == "tourism") & xf.period.str.startswith("attractions")]
cs = tour[tour.metric == "casual_share_trip_weighted"].set_index("period").value * 100
n = tour[tour.metric == "n_station_years"].set_index("period").value
fig, ax = plt.subplots(figsize=(10, 5.4))
labels = [p.replace("attractions ", "") for p in cs.index]
bars = ax.bar(labels, cs.values, width=0.55, color="#3A5BA8")
for bar, v, k in zip(bars, cs.values, n.loc[cs.index].values):
    ax.annotate(f"{v:.0f}%", (bar.get_x() + bar.get_width() / 2, v), xytext=(0, 5), textcoords="offset points",
                ha="center", fontsize=10, fontweight="bold", color=INK)
    ax.annotate(f"{int(k):,} station-years", (bar.get_x() + bar.get_width() / 2, 0), xytext=(0, 6),
                textcoords="offset points", ha="center", fontsize=8, color="white")
ax.set_ylim(0, 40); ax.grid(axis="x", visible=False)
ax.set_xlabel("Places of Interest and Toronto Attractions within 500 m of the station")
ax.set_ylabel("Casual (non-member) share of trips (%)")
finish(fig, ax, "Tourist areas are not where casual riders concentrate",
       "Casual share of trips by attractions nearby, 2019\u201321 and 2024\u201325 (2022\u201323 left out: raw rider-type counts not comparable).",
       "attractions_vs_casual_share.png")
