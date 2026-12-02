# SMARTGRID-X

**Occupancy-aware energy-waste and anomaly analysis of the I-BLEND campus dataset.**

MD3135 Data Science course project — T.Y. B.Tech, Vishwakarma Institute of
Technology, Pune.

![Energy used while nearly empty, and power when empty as a share of average](figures/fig_05_headline.png)

**Left:** the share of each building's energy spent while it is nearly empty.
**Right:** how hard it is still working when nobody is there — the number this
project exists to measure.

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/rajshinde0/Smartgrid/blob/main/colab/SMARTGRID_X.ipynb)

**Run it without installing anything** — the Colab notebook clones this repo,
fetches the data, executes the analysis and checks its own numbers against the
published ones. No setup, no account beyond a Google login.

Each phase also opens on its own. Any notebook under `notebooks/` can be opened
straight from GitHub in Colab and run cell by cell — the first cell clones the
repo and fetches what that phase needs, and does nothing outside Colab:

| Phase | | Phase | |
|---|---|---|---|
| 0 Explore | [open](https://colab.research.google.com/github/rajshinde0/Smartgrid/blob/main/notebooks/00_explore.ipynb) | 5 Wasted energy | [open](https://colab.research.google.com/github/rajshinde0/Smartgrid/blob/main/notebooks/05_waste.ipynb) |
| 1 Data preparation | [open](https://colab.research.google.com/github/rajshinde0/Smartgrid/blob/main/notebooks/01_data_prep.ipynb) | 6 Anomaly experiment | [open](https://colab.research.google.com/github/rajshinde0/Smartgrid/blob/main/notebooks/06_anomaly.ipynb) |
| 2 Statistics and EDA | [open](https://colab.research.google.com/github/rajshinde0/Smartgrid/blob/main/notebooks/02_stats_eda.ipynb) | 7 Delivery | [open](https://colab.research.google.com/github/rajshinde0/Smartgrid/blob/main/notebooks/07_final.ipynb) |
| 3 PCA | [open](https://colab.research.google.com/github/rajshinde0/Smartgrid/blob/main/notebooks/03_pca.ipynb) | 8 Weather | [open](https://colab.research.google.com/github/rajshinde0/Smartgrid/blob/main/notebooks/08_weather.ipynb) |
| 4 Regression | [open](https://colab.research.google.com/github/rajshinde0/Smartgrid/blob/main/notebooks/04_regression.ipynb) | 9 Waste forecasting | [open](https://colab.research.google.com/github/rajshinde0/Smartgrid/blob/main/notebooks/09_forecast.ipynb) |

Phases 0 and 1 fetch the raw 1.6 GB; the rest fetch Phase 1's saved output and
start immediately.

We pair four years of 1-minute electricity readings from seven IIIT-Delhi
buildings with WiFi-derived occupancy counts, and ask three questions:

1. **Main —** what percentage of each building's energy is used during
   low-occupancy periods?
2. How well do occupancy and time of day predict power?
3. Does an anomaly detector that knows about occupancy beat one that only knows
   the time?

> **Start with [`docs/PROJECT_SUMMARY.md`](docs/PROJECT_SUMMARY.md)** — the whole
> project in about 5,800 words, figures included. The full working document is
> [`docs/PROJECT_REPORT.md`](docs/PROJECT_REPORT.md) (~33,000 words, every number
> generated from code). Both are designed to be read on their own; you do not
> need to open the notebooks to follow either.

## What we found

**When these buildings are at their emptiest, they still draw 62%–85% of their
average power.** In every one of the seven, the base load — the part drawn
whether or not anyone is present — is the larger share of consumption.

As an external check, applying the clock-based definition used by Masoso &
Grobler (2010) to this data gives 55.2% for the Academic building and 55.0% for
the Library, against their published 56%.

**Almost none of that is air conditioning.** Delhi airport weather for the exact
analysis window lets us split low-occupancy power into the part that responds to
heat and the part that does not. In the four buildings where the split can be
identified at all, cooling accounts for **1%–9%** of it. So the waste is a
controls and scheduling problem — equipment left running on a timetable nobody
revisits — rather than a thermostat problem, and the remedy is correspondingly
cheaper.

![Low-occupancy power split into schedule-driven and weather-driven](figures/fig_08_waste_decomposition.png)

![Mean power against outdoor temperature, by building](figures/fig_08_temperature_response.png)

The second chart is the check that licensed the first. Facilities climbs **+62%**
from mild to hot weather; Lecture *falls* **−12%** — a building that is shut
cannot respond to heat, so the negative control works.

Two secondary results, both modest and both reported honestly:

- **Occupancy is a weak predictor of power**, and weaker than it first looked.
  It adds +0.107 validation R² over a time-only model — but only **+0.078** once
  outdoor temperature is also known, a 27% shrinkage. Occupancy and heat are
  both seasonal, and this campus empties in exactly the months Delhi is hottest.
- **An occupancy-aware anomaly detector is better, but only just** — ahead on
  all five fair comparisons by one to three percentage points each, with the
  gains concentrated on sustained waste rather than spikes.

![Detector T against Detector O across both framings](figures/fig_06_detector_comparison.png)

On the comparison this project originally specified — a fixed cutoff — the
occupancy-aware detector comes out **worse**. That result is reported first
rather than buried, and then explained.

We also found, without looking for it, that **campus consumption grew 32%–48%
between 2014 and 2017**.

### Honest about the data

![Missing data by building and month](figures/fig_01_missing_heatmap.png)

The seven buildings are not equally trustworthy and the analysis says so per
building rather than averaging the problem away. The Lecture building is only
**18.9%** usable — its meter reads zero for 25,501 hours — and it is kept in
every table with that coverage visible, because dropping the one building that
embarrasses the method is how an analysis becomes dishonest.

---

## Repository layout

```
.
├── Dataset/                    # I-BLEND source data — READ-ONLY, never committed
├── notebooks/
│   ├── 00_explore.ipynb        # the executed notebooks: the graded artefacts
│   ├── 01_data_prep.ipynb      #   00 profile · 01 build · 02 stats · 03 PCA
│   ├── ...                     #   04 regression · 05 waste · 06 anomaly
│   ├── 09_forecast.ipynb       #   07 report · 08 weather · 09 forecast
│   └── src_py/                 # percent-format source of each notebook
│
├── src/                        # reusable logic, imported by every notebook
│   ├── config.py               # paths, building registry, EVERY threshold
│   │
│   ├── ingest.py               # chunked CSV -> 10-minute parquet cache
│   ├── occupancy.py            # WiFi counts, and what "low occupancy" means
│   ├── weather.py              # Delhi METAR, cooling degree hours, base temp
│   │
│   ├── clean.py                # dead meters, outliers, which gaps may be filled
│   ├── features.py             # calendar features, semester flag, lags
│   ├── build.py                # assembles one merged table per building
│   │
│   ├── explore.py              # Phase 0 profiling without loading everything
│   ├── stats.py                # descriptives, distribution fits, hypothesis tests
│   ├── pca.py                  # daily load profiles and their components
│   ├── models.py               # the regression models (RQ2)
│   ├── waste.py                # the headline calculation (RQ1)
│   ├── anomaly.py              # the detector experiment (RQ3)
│   │
│   ├── viz.py                  # chart style, palette, the no-dual-axis rule
│   ├── report.py               # writes generated tables into the report
│   ├── dashboard.py            # scores every interval once, saves for Streamlit
│   └── nbbuild.py              # percent-format .py -> .ipynb
│
├── colab/SMARTGRID_X.ipynb     # run the whole project on a free Colab runtime
├── dashboard/
│   ├── app.py                  # Streamlit dashboard
│   ├── bootstrap.py            # fetches its data on a fresh deploy
│   └── requirements.txt        # slim deploy-only dependency set
├── docs/
│   ├── PROJECT_REPORT.md       # the master document
│   ├── README.md               # index: where to enter the report
│   ├── bugFix1.md, bugFix2.md  # two rounds of code review, written up
│   └── planning/               # the original brief, kept unedited
├── tools/                      # fetch data + cache, build+execute, leak guard
├── results/                    # 55 CSV tables the report and dashboard read
├── figures/                    # all 49 charts used in the report
├── data/                       # parquet + weather cache — generated, not committed
└── progress.md                 # running log: done / found / next
```

`src/__init__.py` carries the same map with the dependency order, if you are
reading the package rather than this file.

## Setup

```bash
python -m pip install -r requirements.txt
python -m ipykernel install --user --name python3
```

`requirements.txt` pins exact versions and needs **Python 3.13+**, because every
number in the report was produced by that exact stack. On an older Python — or
anywhere hosted — use `requirements-portable.txt`, which expresses the same
stack as lower bounds and installs on 3.10–3.12.

Then fetch the data (about 1.6 GB, deliberately **not** in this repository):

```bash
python tools/get_data.py          # energy, occupancy and semester calendar
python tools/get_data.py --all    # also the 2018 campus weather file
```

This pulls the I-BLEND collection from figshare
(<https://doi.org/10.6084/m9.figshare.c.3893581>) and unpacks it into
`Dataset/`. To do it by hand instead, download the collection and unzip it so
that `Dataset/energy_dataset/` and `Dataset/IIITD_occupancy_dataset/` exist.

Outdoor weather for the analysis window is a separate source — Delhi airport
METAR, fetched on first use by `src/weather.py` and cached to `data/weather/`.
The analysis runs without it; the Phase 8 sections are simply skipped.

## Running the notebooks

Run them in order; each one caches its outputs so later phases are fast.

```bash
python tools/build_and_run.py 00_explore
python tools/build_and_run.py 01_data_prep
...
python tools/build_and_run.py 09_forecast
```

`tools/build_and_run.py` converts the percent-format source in
`notebooks/src_py/` into a notebook and executes it end to end with
`nbconvert`, failing loudly if any cell raises. A notebook is never committed
unless that command exits 0.

Phase 1 takes a few minutes on first run and seconds afterwards. To execute an
existing notebook directly:

```bash
python -m nbconvert --to notebook --execute --inplace notebooks/00_explore.ipynb
```

## Skipping the slow phase

Phase 1 turns 1.6 GB of raw 1-minute readings into 10-minute tables and is by
far the slowest step. Its output is published as a GitHub Release asset, so a
fresh machine can skip straight to the analysis:

```bash
python tools/get_cache.py --full        # 278 MB, lets Phases 2-8 run immediately
python tools/get_cache.py --dashboard   # 34 MB, just what the dashboard reads
python tools/get_cache.py --list        # show what the release holds
```

These are **derived** outputs, not raw data — the raw dataset stays on figshare
under its DOI. They live in a Release rather than the repository so that the
no-data rule holds: nothing data-shaped is ever committed.

They are a snapshot of one verified run. **If you re-run the pipeline and any
number moves, rebuild and re-upload the assets** or the fast path will serve
stale data. `get_cache.py` prints the release tag on every fetch so the staleness
is visible.

## Dashboard

```bash
streamlit run dashboard/app.py
```

Pick a building and a date range to get power, occupancy and outdoor temperature
on one shared clock, with anomalies flagged and low-occupancy periods shaded.
The overview and published comparisons use saved project results. Open
**Machine Learning Lab** to estimate power from a WiFi device count, compare
six published models, or inspect flagged timestamps. Under **Train live**,
fit an occupancy-only linear regression or random forest on the saved training
partition. Live scores use the later test partition and stay in the browser session.

If the parquet files are missing:

```bash
python -c "import sys; sys.path.insert(0, '.'); from src import dashboard; dashboard.export_all()"
```

## Tests

```bash
python -m pip install -r requirements-dev.txt
python -m pytest tests/ -q
```

A focused regression suite: **78 tests, about 8 seconds**, entirely on
synthetic data — it needs no `Dataset/`, no parquet cache and no network, so it
runs on a bare clone.

Almost all of that 8 seconds is importing scikit-learn for the three model
tests; the tests themselves total well under a second.

It is not broad coverage and does not try to be. Each test pins either a bug
that actually happened — including the worst one, where the build step summed
raw power and silently discarded every interpolated value — both rounds in [`docs/bugFix1.md`](docs/bugFix1.md) and
[`bugFix2.md`](docs/bugFix2.md) found their bugs in small pure functions — or an
invariant the report depends on, such as the low-occupancy threshold being
relative to each building's own scale.

The suite sits *alongside* the notebook-diff check rather than replacing it.
That check is a real regression test, but it takes 13 minutes and only catches a
bug that moves a published number; the interpolation bug stayed hidden for weeks
precisely because it moved none.

## Rules this project follows

- **`Dataset/` is read-only.** Nothing writes to it, and it is never committed.
  `python tools/check_no_data.py` fails the build if any data file, parquet, or
  file over 50 MB gets staged.
- **Every number in the report comes from executed code.** The report contains
  named blocks that the notebooks fill via `src/report.py`; nothing is typed by
  hand. Anything not yet computed reads "pending Phase N", and `07_final`
  asserts that none remain.
- **Never load all 1.6 GB at once.** One meter at a time, in chunks, cached to
  10-minute parquet and reused.
- **Every judgement call is logged.** Section 7 of the report is a 53-row
  decision log: the options considered, the one chosen, why, and what it did to
  the results — including the decisions that made a finding smaller.
- **Notebooks are committed only after they execute cleanly end to end.**

## Data sources

Rashid, H., Singh, P. & Singh, A. (2019). *I-BLEND, a campus-scale commercial and
residential buildings electrical energy dataset.* **Scientific Data** 6, 190015.
<https://www.nature.com/articles/sdata201915>

Outdoor weather: METAR observations for Delhi IGI (VIDP) from the Iowa
Environmental Mesonet ASOS archive, <https://mesonet.agron.iastate.edu/ASOS/>.
The airport is about 25 km from campus, so this is a measured proxy for campus
weather rather than a measurement of it — stated wherever a weather number
appears.
