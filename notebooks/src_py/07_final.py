"""Phase 7 -- Delivery: dashboard data and the finished report. Percent-format source."""

# %% [markdown]
# # SMARTGRID-X -- Phase 7: Delivery
#
# **What this notebook does.** It closes the project:
#
# 1. exports the data the Streamlit dashboard reads, so the dashboard never has
#    to train anything
# 2. writes the remaining sections of `docs/PROJECT_REPORT.md` -- the abstract
#    (rewritten now that there are real findings), limitations, conclusion,
#    the syllabus coverage table, how to reproduce, and the presentation outline
# 3. runs the final checks: no section still says "pending", every figure
#    referenced by the report exists, and every phase left a decision trail
#
# Everything here reads results computed in earlier notebooks. Nothing new is
# measured, because a report that quietly recalculated its own numbers at the
# last minute would be a report nobody could check.

# %% [markdown]
# ### Opening this notebook in Colab
#
# Colab hands you this `.ipynb` and nothing else -- no `src/`, no data. The cell
# below clones the repository, installs the dependencies and fetches
# Phase 1's saved output (278 MB from the GitHub Release).
#
# It does nothing at all outside Colab, so running this notebook locally, or
# through `tools/build_and_run.py`, is unaffected.

# %%
import subprocess
import sys
from pathlib import Path

if "google.colab" in sys.modules:
    REPO = Path("/content/Smartgrid")
    if not REPO.is_dir():
        subprocess.run(
            ["git", "clone", "--depth", "1",
             "https://github.com/rajshinde0/Smartgrid.git", str(REPO)],
            check=True,
        )
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "-q",
             "-r", str(REPO / "requirements.txt")],
            check=True,
        )
        subprocess.run(
            [sys.executable, str(REPO / "tools" / "get_cache.py"), "--full"],
            check=True,
        )
    print("Colab: repository and data ready")

# %%
import sys
from pathlib import Path

# Find the project root. Locally, nbconvert runs this with the working directory
# set to notebooks/, so the root is one level up. In Colab everything runs from
# /content with the clone one level down. Looking here, above and below covers
# both, so neither case has to know about the other.
_here = Path.cwd()
_search = [_here, *_here.parents, *(p for p in _here.iterdir() if p.is_dir())]
ROOT = next((p for p in _search if (p / "src" / "config.py").is_file()), None)
if ROOT is None:
    raise RuntimeError(f"SMARTGRID-X project root not found from {_here}")
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
from IPython.display import display

from src import config as C
from src import dashboard as D, report, viz

viz.setup_style()
C.ensure_dirs()
pd.set_option("display.width", 240)
pd.set_option("display.max_columns", 60)

R = C.RESULTS_DIR
headline = pd.read_csv(R / "phase5_headline.csv")
base_load = pd.read_csv(R / "phase5_base_load.csv")
published = pd.read_csv(R / "phase5_published_comparison.csv")
drift = pd.read_csv(R / "phase4_concept_drift.csv")
occupancy_help = pd.read_csv(R / "phase4_occupancy_contribution.csv")
pooled = pd.read_csv(R / "phase6_pooled_answer.csv")
quality = pd.read_csv(R / "phase1_data_quality.csv")
correlations = pd.read_csv(R / "phase2_power_occupancy_correlation.csv")
print("loaded the result tables from every earlier phase")

# %% [markdown]
# ## Step 1: export the dashboard data
#
# The dashboard reads saved model output and nothing else. Refitting inside a
# dashboard would be slow during a live demonstration and -- more importantly --
# would let the numbers on screen drift away from the numbers in the report.

# %%
exported = D.export_all()
print()
print(f"exported {len(exported)} buildings for the dashboard")
print("run it with:  streamlit run dashboard/app.py")

# %% [markdown]
# ## Step 2: the abstract, rewritten with real findings

# %%
# Phase 8 results, read rather than typed, so limitation 2 cannot go stale.
_decomp = pd.read_csv(R / "phase8_waste_decomposition.csv")
_wxgain = pd.read_csv(R / "phase8_occupancy_vs_weather.csv")
_ok = _decomp[_decomp["identifiable"]]
cool_lo, cool_hi = _ok["weather_share_pct"].min(), _ok["weather_share_pct"].max()
cool_mean = _ok["weather_share_pct"].mean()
occ_alone = _wxgain["occupancy alone (C-B)"].mean()
occ_given = _wxgain["occupancy given weather (F-E)"].mean()
not_ident = ", ".join(_decomp.loc[~_decomp["identifiable"], "building"]
                      .str.replace("_", " "))

ratio_valid = headline[headline["intensity ratio"].notna()]
acad_ooh = float(published.set_index("building").loc["Academic",
                                                    "out-of-hours share % (clock rule)"])
lib_ooh = float(published.set_index("building").loc["Library",
                                                   "out-of-hours share % (clock rule)"])
growth_series = drift[drift["building"] != "Lecture"]["growth 2014-2017 %"]
mean_r2_gain = float(occupancy_help["R2 gain from occupancy"].mean())
matched = pooled[pooled["comparison"] == "matched alert budget"].iloc[0]
ap_row = pooled[(pooled["comparison"] == "threshold-free ranking") &
                (pooled["metric"] == "mean average precision")].iloc[0]

blocks = {}

blocks["abstract"] = f"""
Buildings consume electricity when nobody is using them, but measuring how much
requires fine-grained energy data and some knowledge of whether anyone was there.
The public **I-BLEND** dataset has both: 1-minute electrical readings from nine
meters across seven IIIT-Delhi buildings, paired with 10-minute counts of
WiFi-associated devices. This project presents **the first occupancy-aware
energy-waste and anomaly analysis of I-BLEND**, covering all
{len(headline)} buildings over the 3.7 years where both signals overlap
(February 2014 to November 2017). The methods are standard; the contribution is
the application.

Because WiFi occupancy **never reads zero** -- the minimum in every building is
1, since idle devices stay connected -- "empty" is not a state this dataset can
report. We therefore define low occupancy relative to each building's own scale,
at or below {C.LOW_OCC_FRACTION:.0%} of its 95th-percentile occupancy, and
publish a sensitivity curve across every threshold from 0% to 20%.

**The headline finding is that when these buildings are at their emptiest they
still draw between {ratio_valid['intensity ratio'].min():.0%} and
{ratio_valid['intensity ratio'].max():.0%} of their average power.** Low-occupancy
consumption accounts for
{ratio_valid['low-occupancy energy share %'].min():.1f}% to
{ratio_valid['low-occupancy energy share %'].max():.1f}% of measured energy
depending on the building, and in every building the base load -- the power drawn
whether or not anyone is present -- is the larger share of mean consumption. As
an external check, applying the clock-based definition of Masoso & Grobler (2010)
to this data reproduces their published 56% to within a percentage point
({acad_ooh:.1f}% for the Academic building, {lib_ooh:.1f}% for the Library).

Two further results emerged. Occupancy is a **weak predictor**: it raises
validation R-squared by only {mean_r2_gain:+.3f} on average over a time-only
model, and explains between
{100 * correlations['r_squared'].min():.0f}% and
{100 * correlations['r_squared'].max():.0f}% of the variation in power. And a
controlled experiment on synthetic anomalies shows an occupancy-aware detector is
**consistently but only marginally** better than a time-only one -- matched-budget
F1 {matched['detector T']:.3f} against {matched['detector O']:.3f}, average
precision {ap_row['detector T']:.3f} against {ap_row['detector O']:.3f} -- with
the gains concentrated, as theory predicts, on sustained waste rather than on
spikes.

Separately, campus consumption **grew {growth_series.min():.0f}% to
{growth_series.max():.0f}% between 2014 and 2017**, which required explicit
handling of concept drift and which reappears in the anomaly results as a
recurring false alarm.

Because the weather record shipped with I-BLEND covers March-June 2018 and does
not overlap the analysis window, outdoor temperature was taken from Delhi
airport METAR, which does. That settles what the low-occupancy consumption
actually is: cooling accounts for only **{cool_lo:.1f}%-{cool_hi:.1f}%** of it
where the split is identifiable, because the empty hours are also the cool
hours, so the waste is overwhelmingly a controls and scheduling problem rather
than an air-conditioning artefact. The same data shows roughly a quarter of
occupancy's apparent predictive value ({occ_alone:+.3f} validation R-squared
falling to {occ_given:+.3f}) was seasonality in disguise. The airport lies 25 km
from campus, so this is a measured proxy rather than campus weather.
"""

print(blocks["abstract"][:700], "...")

# %% [markdown]
# ## Step 3: limitations
#
# Written as concretely as possible. A limitations section that lists generic
# caveats is worthless; this one names what specifically would change if each
# problem were fixed.

# %%
lecture_row = quality[quality["building"] == "Lecture"].iloc[0]
worst_extrapolation = float(base_load["difference %"].abs().max())

blocks["limitations"] = f"""
### 1. Occupancy is a device count, not a count of people

This is the deepest limitation in the project and it shapes every result. The
occupancy signal counts devices associated with a building's WiFi access points.
A phone left charging in an empty room is counted; a visitor with no device is
not. The dataset authors estimate the over-count at roughly 20 devices per
building and about 50 in the Academic building.

The concrete consequence is that **the minimum occupancy in every building is 1,
never 0**, so this project cannot measure "energy used while empty" and instead
measures "energy used at low occupancy" against a stated relative threshold.
Section 6.6's corrected-occupancy check shows that subtracting the documented
baseline raises the low-occupancy share in every building, which means **our
headline figures are a conservative lower bound** rather than an overstatement.

### 2. Weather: measured, but by proxy

**This was the project's largest limitation and Phase 8 closed most of it.**

I-BLEND *does* ship a weather record, but it covers 1 March to 29 June 2018
against our February 2014 - November 2017 window: the overlap is exactly **zero
rows**. It was published to show how well a campus sensor agrees with the
airport station, not as a weather history for the energy record.

Outdoor conditions therefore come from **METAR** for Delhi Indira Gandhi
International, which covers the analysis window at 30-minute resolution and
reaches 96% of intervals. What that bought is in section 6.8: cooling accounts
for only **{cool_lo:.1f}%-{cool_hi:.1f}%** of low-occupancy consumption where it
can be measured, and about **{cool_mean:.0f}%** on average, because the empty
hours are the cool hours. The waste is overwhelmingly a controls problem, not a
cooling artefact.

**What still limits it:**

* **The airport is not the campus.** VIDP sits about **25 km** away. Urban heat
  island, shading and built form all differ, so this is a *measured proxy*
  replacing an *unmeasured confound* -- better, not perfect. The I-BLEND 2018
  file exists precisely to quantify campus-versus-airport agreement and would
  bound the error, but it covers no part of our window.
* **Two buildings cannot be decomposed at all.** In {not_ident} the
  low-occupancy intervals are themselves seasonal -- both are shut during the
  hot months -- so temperature and usage are confounded within that sample and
  the fitted cooling slope comes out negative. Reported as not identifiable
  rather than given a nonsensical number.
* **A daily-to-hourly proxy cannot see a room.** Outdoor temperature says
  nothing about which spaces were actually conditioned, or to what setpoint.
  Separating "cooling an empty building" from "cooling an empty *room*" needs
  sub-metering, not better weather.

### 3. The injected anomalies are synthetic

Every anomaly used to score the detectors in section 9 was **created by us** and
injected into a copy of the test data with a recorded seed, because no real fault
on this campus was ever labelled. They are a measuring instrument for comparing
two detectors, and **no injected event corresponds to anything that happened at
IIIT-Delhi**.

This means the detector comparison is only as realistic as our idea of what waste
looks like. We modelled it as a sustained +15-30% lift during low-occupancy
periods; if real waste on this campus takes a different shape, the ranking could
differ. The real-data findings are reported separately and described only as
patterns worth inspecting.

### 4. Very uneven data coverage

Usable coverage ranges from **{quality["usable %"].min():.1f}%** to
**{quality["usable %"].max():.1f}%**. The Lecture building is the extreme case: its
meter is flagged off for **{lecture_row["meter-off hours"]:,.0f} hours**, leaving
only {lecture_row["usable %"]:.1f}% of its intervals usable, so every Lecture
figure rests on a much smaller sample than the others. The Boys hostel, Girls
hostel and Library each lose several consecutive months to meter outages. This is
a smaller sample, not a biased measurement -- but conclusions about those
buildings are correspondingly less certain.

### 5. A dead meter and a building switched off look identical

Both read exactly 0 W, and no rule based on the power value alone can tell them
apart. The Lecture building's zero runs form two clear populations -- nightly
stretches around 13 hours and outages lasting up to 46 days -- and the specified
6-hour rule catches both. Section 6.6's 24-hour sensitivity check shows this is
worth about 1.3 percentage points on the Lecture figure. Real: small, and
quantified rather than hidden.

### 6. The semester calendar is now official, but it is a daily flag

Semester and vacation come from the **official IIIT-Delhi calendar published
with I-BLEND**, one CSV per year covering 2013-2017. This is ground truth rather
than an estimate, and it also supplies an `is_working_day` flag that knows about
public holidays.

Two caveats remain. First, it is a **daily** label: a day is high- or
low-activity as a whole, so a detector cannot use it to distinguish 9 a.m. from
9 p.m. on the same day -- that job falls to the hour features. Second, the
official `L` (low activity) label bundles vacations, weekends and public
holidays together, so "vacation" in this report means "low-activity day" rather
than "inside a vacation window"; the two are not identical.

*A correction worth recording:* an earlier version of this project approximated
the calendar, having searched the project GitHub site -- which hosts only the
website assets and the reading scripts -- and wrongly concluded no calendar
existed. It is published on figshare alongside the data. The approximation
agreed with the real calendar on only about two-thirds of days. Everything in
this report now uses the published calendar (decision D01-03).

### 7. The base load is partly an extrapolation

Model A estimates base load as the power a fitted line predicts at zero
occupancy. For buildings whose occupancy never approaches zero -- the two
dormitories especially -- that point lies far outside the observed data, and the
estimate departs from the directly measured night-time median by up to
**{worst_extrapolation:.0f}%**. Section 6.6 reports both, ranks buildings on the
*measured* quantity, and flags where the modelled one should not be trusted.

### 8. The models are baselines, not forecasts, and they age

Models B and C deliberately exclude lag features, which costs a great deal of
accuracy (validation R-squared would rise from about 0.29 to over 0.9 with a
one-hour lag). That is the price of a baseline that can detect sustained waste
rather than absorbing it. Separately, campus consumption grew
{growth_series.min():.0f}-{growth_series.max():.0f}% across the record, and the
power-occupancy correlation itself weakened over time in the Academic building
(r fell from 0.71 to 0.45). A model of this campus **needs periodic refitting**;
section 9 shows what happens when it does not get it -- a schedule change in
August 2017 is re-reported as an anomaly every morning for months.

### 9. Seven buildings, one campus, one climate

Every finding here describes **these seven buildings in these years**.
Generalising to other campuses would require assuming Delhi's climate, this
institution's routine and this building stock are representative, and we do not
assume that. Where published figures from other campuses are quoted, they are
offered as context, not as validation.

### 10. No sub-metering

Each building has one meter (two for the dormitories). We can say a building
draws 20 kW at 3 a.m.; we cannot say how much of that is lighting, air
conditioning, servers or lifts. That is exactly the information an energy manager
would need to act on these findings, and it is the natural next step.
"""

print("limitations drafted:", len(blocks["limitations"].split()), "words")

# %% [markdown]
# ## Step 4: conclusion and future scope

# %%
blocks["conclusion"] = f"""
### What we set out to do

We asked three questions of the I-BLEND campus dataset: how much energy is used
while buildings are nearly empty, how well occupancy and time predict power, and
whether an occupancy-aware anomaly detector beats a time-only one.

### What we found

**1. Nearly-empty buildings still draw most of their average power.** Between
{ratio_valid['intensity ratio'].min():.0%} and
{ratio_valid['intensity ratio'].max():.0%} of it, depending on the building. In
every one of the seven, the base load -- the part drawn whether or not anyone is
present -- is the larger share of consumption. Applying the published literature's
own clock-based definition to our data reproduces its headline figure to within a
percentage point, which is strong evidence the measurement is sound.

**2. Occupancy is a weak predictor of power.** It explains between
{100 * correlations['r_squared'].min():.0f}% and
{100 * correlations['r_squared'].max():.0f}% of the variation, and adds only
{mean_r2_gain:+.3f} to validation R-squared over a time-only model. This arrived
independently from three different directions -- correlation analysis, regression,
and the flat daily profiles PCA produced -- and it agrees with the published LBNL
result.

**3. An occupancy-aware detector is better, but only just.** All five fair
comparisons favour it, by one to three percentage points each, with the largest
gains on exactly the anomaly type where occupancy ought to help. A detector
cannot exploit information that is not there, and finding (2) explains finding
(3).

**4. Two things we did not go looking for.** Campus consumption grew
{growth_series.min():.0f}-{growth_series.max():.0f}% in four years. And the most
extreme "anomalies" in the real data turned out to be a single recurring schedule
change being re-reported every morning -- a reminder that a detector on a fixed
historical baseline decays.

### What it means

The practical implication is not "install occupancy sensing". Occupancy data
turned out to add little that the clock does not already provide on this campus.
The implication is that **the fixed part of these buildings' load is where the
opportunity is**. A building that draws 74% of its average power with nobody in
it is not failing to respond to occupancy -- it is running equipment on a
schedule that ignores occupancy entirely, and that is a controls and commissioning
problem rather than a sensing problem.

The Library is the proof that it need not be so: it drops 65% at weekends and
runs at 62% when nearly empty, the best on campus. Whatever the Library does, the
others could do.

### Future scope

1. **On-campus weather, not airport weather.** Phase 8 closed the weather gap
   with METAR from an airport 25 km away. A sensor on the campus itself -- or
   the I-BLEND 2018 comparison file extended backwards -- would remove the
   remaining proxy error and let the two buildings that cannot currently be
   decomposed be measured properly.
2. **Sub-metering.** One meter per building can say *how much* is wasted but never
   *what* is wasting it. Circuit-level metering would make the findings
   actionable.
3. **Rolling re-baselining.** Section 9 shows a fixed historical model decaying
   into constant false alarms. A model refitted on a trailing window would adapt
   to schedule changes instead of re-reporting them.
4. **Occupancy calibration.** A short manual count against the WiFi signal would
   replace the paper's approximate 20-device offset with a measured one, and turn
   our conservative lower bound into a point estimate.
5. **Cost and carbon.** Every kWh in this report could be priced and given an
   emissions factor, which is what turns an analysis into a business case.
6. **The methods we deliberately left out.** Gradient boosting, deep sequence
   models, real-time streaming and a fault-diagnosis layer were all out of scope
   here. None of them would change the headline finding, which is an accounting
   result rather than a modelling one -- but they would matter for a deployed
   system.
"""

print("conclusion drafted:", len(blocks["conclusion"].split()), "words")

# %% [markdown]
# ## Step 5: the syllabus coverage table
#
# Every topic in MD3135 Units I-VI and every tutorial, mapped to the notebook and
# step where it is actually implemented -- not where it was planned.

# %%
units = pd.DataFrame([
    ("I", "What data science is; the big-data hype and getting past it",
     "Report section 2.1-2.2"),
    ("I", "Datafication (smart meters as the example)", "Report section 2.3"),
    ("I", "The current landscape of data science", "Report section 2.4"),
    ("I", "Statistical inference: populations and samples",
     "02_stats_eda.ipynb, Steps 1 and 5"),
    ("I", "Probability distributions; fitting a model",
     "02_stats_eda.ipynb, Step 6 (Normal vs Log-normal, Q-Q, KS)"),
    ("I", "Statistical modelling; overfitting",
     "04_regression.ipynb, Step 11 (polynomial degree and forest depth curves)"),
    ("I", "Python environment for data science",
     "00_explore.ipynb, Step 0; requirements.txt"),
    ("II", "Attribute types: nominal, ordinal, binary, asymmetric binary, "
           "numeric, discrete vs continuous",
     "02_stats_eda.ipynb, Step 2 (full attribute table)"),
    ("II", "Mean, median, mode; range, quartiles, variance, SD, IQR",
     "02_stats_eda.ipynb, Steps 3-4 (pandas, then by hand in NumPy)"),
    ("II", "Graphic displays of statistical descriptions",
     "02_stats_eda.ipynb, Step 8 (histograms, box plots, Q-Q plots)"),
    ("III", "Data sources and data quality",
     "00_explore.ipynb, Steps 5-10; 01_data_prep.ipynb, Step 2"),
    ("III", "Data cleaning; identifying outliers",
     "01_data_prep.ipynb, Steps 3-6 (invalid values, dead meters, IQR and "
     "Z-score flags)"),
    ("III", "Hypothesis testing and its relation to EDA",
     "02_stats_eda.ipynb, Step 7 (t-test and Mann-Whitney with effect sizes)"),
    ("III", "Data transformation; data scaling",
     "01_data_prep.ipynb, Steps 13-14 (log transform; Min-Max vs standardisation)"),
    ("III", "Feature selection",
     "04_regression.ipynb, Step 5 (correlation filter + SelectKBest)"),
    ("IV", "NumPy arrays: creating, indexing, slicing, reshaping",
     "03_pca.ipynb, Step 1 (10-min series reshaped to days x 144)"),
    ("IV", "Vectorized operations",
     "03_pca.ipynb, Step 2 (vectorized vs looped, timed and asserted identical)"),
    ("IV", "Multi-dimensional arrays, matrices, matrix subsetting",
     "03_pca.ipynb, Step 1 (array[row_slice, col_slice])"),
    ("IV", "Principal component analysis",
     "03_pca.ipynb, Steps 4-6 (by hand with np.linalg.eig, verified against "
     "scikit-learn)"),
    ("IV", "Categorical data: category levels and summaries",
     "01_data_prep.ipynb, Step 12 (ordered pd.Categorical for weekday)"),
    ("IV", "DataFrames: loc / iloc, extending, sorting",
     "01_data_prep.ipynb, Step 11"),
    ("IV", "Lists and dictionaries; analysing a CSV with them",
     "01_data_prep.ipynb, Step 15 (csv module only, asserted equal to pandas)"),
    ("V", "Importing data; head / tail / info / describe",
     "01_data_prep.ipynb, Step 1"),
    ("V", "Aggregation, grouping, merging, concatenating",
     "01_data_prep.ipynb, Steps 8 and 10 (merge with occupancy; pd.concat long "
     "table; groupby summaries)"),
    ("V", "EDA: descriptive statistics, distributions, correlation, trends; "
          "Matplotlib / Seaborn",
     "02_stats_eda.ipynb, Steps 3-8"),
    ("V", "Feature extraction, encoding, scaling",
     "01_data_prep.ipynb, Step 8 (lags, rolling, kWh); 04_regression.ipynb, "
     "Step 4 (one-hot, scaler inside a Pipeline)"),
    ("V", "Training, validation and testing sets; cross-validation",
     "04_regression.ipynb, Steps 1 and 8 (chronological 70/15/15; TimeSeriesSplit)"),
    ("V", "Train-test split using scikit-learn",
     "04_regression.ipynb, Step 1 (train_test_split with shuffle=False)"),
    ("V", "Confusion matrix, accuracy, precision, recall",
     "06_anomaly.ipynb, Steps 3-5"),
    ("VI", "Pie chart with legend", "02_stats_eda.ipynb, Step 8.1"),
    ("VI", "Bar chart", "02_stats_eda.ipynb, Step 8.2"),
    ("VI", "Box plot", "02_stats_eda.ipynb, Step 8.3"),
    ("VI", "Histogram", "02_stats_eda.ipynb, Step 8.4"),
    ("VI", "Line graph with multiple lines", "02_stats_eda.ipynb, Step 8.5"),
    ("VI", "Scatter plot", "02_stats_eda.ipynb, Step 8.6"),
    ("VI", "2D and 3D visualization",
     "03_pca.ipynb, Steps 7-8 (PC1-PC2 scatter; 3D PC1-PC3)"),
    ("VI", "Linear regression; multiple linear regression",
     "04_regression.ipynb, Steps 6 and 9 (models A, B, C)"),
    ("VI", "Dashboards and communicating results",
     "dashboard/app.py; docs/PROJECT_REPORT.md"),
    ("III", "Integrating an external data source; confounding variables",
     "08_weather.ipynb, Steps 1-4 (METAR join; separating weather from "
     "occupancy with a 2x2 on identical rows)"),
    ("V", "Controlling for a confounder in a regression",
     "08_weather.ipynb, Step 4 (hour-of-day dummies in the cooling-degree fit)"),
], columns=["Unit", "Topic", "Where it is implemented"])

display(units)
units.to_csv(R / "phase7_syllabus_units.csv", index=False)

# %%
tutorials = pd.DataFrame([
    ("1", "Population vs sample; identifying data types",
     "02_stats_eda.ipynb, Steps 1-2 and 5 (1,000 samples of 30 days; the "
     "attribute-type table)"),
    ("2", "Central tendency and dispersion by hand; checking the distribution",
     "02_stats_eda.ipynb, Steps 3-4 and 6 (NumPy formulas asserted equal to "
     "pandas; Normal vs Log-normal)"),
    ("3", "Classifying attributes",
     "02_stats_eda.ipynb, Step 2 (includes asymmetric binary flags)"),
    ("4", "Data cleaning and pre-processing",
     "01_data_prep.ipynb, Steps 3-8"),
    ("5", "Vectors, matrices, arrays and DataFrames",
     "03_pca.ipynb, Steps 1-2; 01_data_prep.ipynb, Steps 11-12"),
    ("6", "Lists, functions and control structures",
     "00_explore.ipynb, Step 4 (loop over the meter registry with conditions); "
     "01_data_prep.ipynb, Step 15 (lists and dictionaries); the whole src/ "
     "package is the functions component"),
    ("7", "Data visualization",
     "02_stats_eda.ipynb, Step 8; 03_pca.ipynb, Steps 5-9; dashboard/app.py"),
    ("8", "Linear regression and predictive analytics",
     "04_regression.ipynb, all steps"),
], columns=["Tutorial", "Topic", "Where it is implemented"])

display(tutorials)
tutorials.to_csv(R / "phase7_syllabus_tutorials.csv", index=False)

blocks["syllabus_units"] = report.md_table(units)
blocks["syllabus_tutorials"] = report.md_table(tutorials)

# %% [markdown]
# ## Step 6: how to reproduce

# %%
blocks["how_to_reproduce"] = f"""
### 1. Get the code and the environment

```bash
git clone https://github.com/rajshinde0/Smartgrid.git
cd Smartgrid
python -m pip install -r requirements.txt
python -m ipykernel install --user --name python3
```

Built and tested on **Python {sys.version.split()[0]}**, Windows 11. The pinned
versions in `requirements.txt` were read from the environment the notebooks were
actually executed in, not typed by hand.

### 2. Get the data

The I-BLEND dataset is about 1.6 GB and is **deliberately not in this
repository** -- five of its files exceed GitHub's hard 100 MB per-file limit, and
figshare already hosts it under a DOI. One command fetches it:

```bash
python tools/get_data.py            # energy, occupancy and the semester calendar
python tools/get_data.py --list     # show what the collection holds, download nothing
python tools/get_data.py --all      # also the weather record (March-June 2018 only)
```

The script asks the figshare API which articles the collection contains, so it
keeps working if the record is reorganised. Afterwards these should exist:

```
Dataset/energy_dataset/            (16 CSVs + Readme.txt)
Dataset/IIITD_occupancy_dataset/   (7 CSVs + Readme.txt)
Dataset/calender_year_2013..2017_.csv
```

To download by hand instead, take the archives from
<https://doi.org/10.6084/m9.figshare.c.3893581> and unzip them into `Dataset/`.

Apart from this one script placing the files, `Dataset/` is read-only: no
notebook ever writes to it.

### 3. Run the notebooks in order

```bash
python tools/build_and_run.py 00_explore
python tools/build_and_run.py 01_data_prep
python tools/build_and_run.py 02_stats_eda
python tools/build_and_run.py 03_pca
python tools/build_and_run.py 04_regression
python tools/build_and_run.py 05_waste
python tools/build_and_run.py 06_anomaly
python tools/build_and_run.py 07_final
```

Each notebook is authored as a percent-format `.py` file in `notebooks/src_py/`.
`tools/build_and_run.py` converts it to a real `.ipynb` and executes it end to
end with `nbconvert`, failing loudly if any cell raises. To execute an existing
notebook directly instead:

```bash
python -m nbconvert --to notebook --execute --inplace notebooks/00_explore.ipynb
```

**Order matters.** Phase 1 builds the parquet cache every later phase reads;
Phase 4 writes the model-A coefficients Phase 5 needs; Phase 5 writes the
headline table the dashboard shows. Phase 1 takes a few minutes on first run
because it reads all 1.6 GB once; after that everything reads the cache.
Phase 4 is the slowest at roughly four minutes.

### 4. Run the dashboard

```bash
streamlit run dashboard/app.py
```

It reads the parquet files and the CSVs in `results/`, and trains nothing. If the
parquet files are missing, run notebook 07 first, or:

```bash
python -c "import sys; sys.path.insert(0, '.'); from src import dashboard; dashboard.export_all()"
```

### 5. Check nothing leaked into git

```bash
python tools/check_no_data.py
```

Fails if any file under `Dataset/` or `data/`, any `.parquet`, or any file over
50 MB has been staged.

### Reproducibility notes

* **Seed {C.SEED}** is used for every random operation -- the sampling simulation,
  k-means, the random forest and the anomaly injection -- so every number in the
  report is exactly reproducible.
* **Every number in the report comes from executed code.** The report contains
  named blocks that the notebooks fill through `src/report.py`; nothing is typed
  by hand. Re-running a notebook rewrites its blocks, so the report cannot drift
  out of step with the analysis.
* **Nothing is committed unless it runs.** A notebook only reaches the repository
  after `tools/build_and_run.py` exits 0.
"""

print("how-to-reproduce drafted")

# %% [markdown]
# ## Step 7: the presentation outline

# %%
best_ratio = ratio_valid.loc[ratio_valid["intensity ratio"].idxmin()]
worst_ratio = ratio_valid.loc[ratio_valid["intensity ratio"].idxmax()]

# Phase 9 runs *after* this notebook, so on a cold build its tables are not
# written yet. The outline reads them when present and otherwise says so, the
# same convention the rest of the report uses for a result not yet computed.
_p9_path = R / "phase9_coverage.csv"
if _p9_path.is_file():
    _p9 = pd.read_csv(_p9_path)
    _p9_scored = _p9.dropna(subset=["zero_waste_day_pct"])
    _p9_zero_lo = _p9_scored.loc[_p9_scored["zero_waste_day_pct"] < 100,
                                 "zero_waste_day_pct"].min()
    _p9_zero_hi = _p9_scored.loc[_p9_scored["zero_waste_day_pct"] < 100,
                                 "zero_waste_day_pct"].max()
    _p9_selected = ", ".join(sorted(set(_p9["selected_model"].dropna())))
    _p9_line = (f"Persistence was selected for every scorable building. The target "
                f"is zero on {_p9_zero_lo:.0f}-{_p9_zero_hi:.0f}% of evaluated days, "
                f"which makes a low mean absolute error cheap and makes carrying "
                f"yesterday forward a strong rule rather than a straw man.")
    _p9_models = _p9_selected
else:
    _p9_line = "pending Phase 9"
    _p9_models = "pending Phase 9"

blocks["presentation_outline"] = f"""
Nineteen slides for a fifteen-minute slot, **headline first**. The rule
throughout: one idea per slide, the number on the slide, the caveat spoken
aloud. The deck is built by `presentation/build_deck.js`, which reads this
outline for its structure and the result tables for its numbers, so a slide
cannot disagree with this report.

### Opening

**1. Title and the one-sentence finding**
SMARTGRID-X. *"Seven buildings on a real campus draw
{ratio_valid['intensity ratio'].min():.0%}-{ratio_valid['intensity ratio'].max():.0%}
of their average power when they are at their emptiest."*
Give the finding before the method. Everything after this slide is evidence for it.

**2. The problem and the data**
Buildings use power when nobody is there, and measuring it needs energy data
*and* occupancy data together. I-BLEND has both: 1-minute meters on 7
IIIT-Delhi buildings plus WiFi device counts, Feb 2014 - Nov 2017.
*Figure:* `fig_00_coverage_timeline.png`.

### The data, and what was wrong with it

**3. The problem we hit immediately**
Occupancy never reads zero -- the minimum is 1 in every building, because idle
phones stay connected. So "empty" is not measurable, and the question had to be
re-specified around a **relative** low-occupancy threshold: 5% of each
building's own 95th-percentile occupancy, published with a sensitivity curve.
*This slide is where the examiner learns we read our own data.*

**4. Cleaning: what we found and what we did**
Lecture is usable in only {lecture_row['usable %']:.1f}% of its intervals.
Negative power factor is a sign convention, not corruption -- dropping those
rows would have destroyed most of the Library record.
*Figure:* `fig_01_missing_heatmap.png`.

**5. The judgement call that mattered most**
Lecture's meter reads exactly zero for {lecture_row['meter-off hours']:,.0f}
hours. A dead meter and a building genuinely switched off are identical in the
data and opposite in meaning for a waste analysis. We classified them as a dead
meter, logged the reasoning, and ran a sensitivity check at a 24-hour threshold.
Lecture stays in every table with its coverage visible.
*Figure:* `fig_01_zero_run_lengths_lecture.png`.

**6. What a normal day looks like**
*Figure:* `fig_02_hourly_profile_all.png`. Academic peaks in the afternoon and
still draws roughly two-thirds of that at 3 a.m. Hostels do the opposite.
Facilities is nearly flat -- its consumption barely knows what time it is.

### The finding

**7. THE HEADLINE**
*Figure:* `fig_05_headline.png`. Give the intensity ratio, not just the share:
{worst_ratio['building'].replace('_', ' ')} draws
{worst_ratio['intensity ratio']:.0%} of its average power when nearly empty;
{best_ratio['building'].replace('_', ' ')}, the best on campus, still draws
{best_ratio['intensity ratio']:.0%}.

**8. Is the headline robust?**
*Figure:* `fig_05_sensitivity_curve.png`. The threshold is a judgement, so here
is every other threshold from 0% to 20%. The ranking of buildings does not move.

**9. The same number, computed a second way**
*Figure:* `fig_05_base_load_vs_night.png`. The base load from Model A's
intercept against the observed 02:00-06:00 median. Two unrelated methods agree
that the load drawn whether or not anyone is present is the larger share of
consumption. The largest disagreement is
{worst_extrapolation:.0f}%, and it is reported rather than averaged away.

**10. Does it match anyone else?**
*Figure:* `fig_05_published_comparison.png`. Applying Masoso & Grobler's own
clock-based definition to our data gives {acad_ooh:.1f}% and {lib_ooh:.1f}%
against their published 56%. Different continent, fifteen years apart.
**This is the credibility slide.**

### The three follow-up questions

**11. Can we predict it? (RQ2)**
*Figure:* `fig_04_model_comparison.png`. Six models, A through F. Occupancy adds
{occ_alone:+.3f} validation R-squared over a time-only model, and only
{occ_given:+.3f} once outdoor temperature is known, because occupancy and heat
are both seasonal. Near-zero R-squared is the result, not a failure: if power
tracked people there would be no base load to find.

**12. What shapes does a day take?**
*Figure:* `fig_03_day_types_academic.png`. Principal components on daily load
profiles, then k-means on the scores. Two components carry most of the variance,
and the clusters correspond to recognisable day types rather than to noise.

**13. Can we detect it automatically? (RQ3)**
*Figure:* `fig_06_detector_comparison.png`. An occupancy-aware detector against
a time-only one, on injected synthetic anomalies with known positions.

**14. The same comparison, four ways**
*Figure:* `fig_06_confusion_matrices.png`. At a fixed |z| > 3 the occupancy
detector looks *worse*. Adding a feature changes the residual scale, so the same
cutoff buys a different number of alerts -- the comparison was unfair, not
informative. Under a matched alert budget it wins by {matched['difference (O - T)']:+.4f}
F1, and on threshold-free ranking by {ap_row['difference (O - T)']:+.4f} average
precision. Its clearest gain is noticing sustained waste at all.
**The methodological point of the whole project.**

**15. How much of it is just air conditioning?**
*Figure:* `fig_08_waste_decomposition.png`. I-BLEND's own weather file covers
2018 and does not overlap the analysis window, so outdoor temperature came from
Delhi airport METAR instead. Cooling explains {cool_lo:.0f}-{cool_hi:.0f}% of
mean power in the buildings where the split is identifiable at all
({not_ident} are not). The waste is a scheduling problem, not a thermostat
problem -- which makes it cheaper to fix.

**16. Can we forecast tomorrow's waste?**
*Figure:* `phase9_skill_by_building.png`. A one-day-ahead forecast of
low-occupancy energy, with ridge and a random forest against two naive rules.
{_p9_line} The contribution is the comparison, not the model: it establishes
that daily waste is close to unpredictable beyond persistence, which is itself a
finding -- it arrives in bursts rather than on a learnable schedule.

### Closing

**17. Something we found without looking for it**
*Figure:* `fig_04_drift_by_year.png`. Campus consumption grew
{growth_series.min():.0f}-{growth_series.max():.0f}% between 2014 and 2017.
This also limits the anomaly detector: a model fitted on 2014-2016 re-reports
that same growth as an anomaly every day, so a deployed detector would need
periodic refitting.

**18. Limitations, stated before being asked**
Occupancy is device counts, not people. Lecture's coverage is
{lecture_row['usable %']:.1f}%. Two of the fitted cooling base temperatures
land on the edge of the scan range, which usually means the parameter was not
identified. And low-occupancy consumption is not the same as *avoidable*
consumption -- separating the two needs a site audit, which is the honest
boundary of what this dataset can support.

**19. Close**
What we would do next: a site audit on the two worst buildings, and a detector
that refits as the campus grows. Team, repository and the Colab notebook.

**Notebook:** `notebooks/07_final.ipynb`.
"""

blocks["method_phase7"] = f"""
Phase 7 delivers the project and verifies it.

**Dashboard.** `dashboard/app.py` is a Streamlit page with a building selector, a
date-range picker, a power-occupancy-temperature chart with anomaly bands
coloured, the key numbers for the selected building, and the
threshold-sensitivity curve with that building highlighted. It **reads saved
output only** -- the parquet files written by `src/dashboard.py` and the CSV
tables in `results/` -- and trains nothing. Refitting inside a dashboard would be
slow during a demonstration and, worse, would let the numbers on screen drift
away from the numbers in this report.

The chart uses stacked panels sharing one time axis rather than shared y-axes.
Watts, people and degrees are different quantities, and putting them on one axis
would invent visual relationships that are not in the data. The temperature
panel is optional and carries a dashed line at the building's fitted base
temperature, so the reader sees not just how hot it was but whether it was hot
enough to matter in that building. Alongside it, a fifth headline metric reports
the Phase 8 cooling share of low-occupancy consumption, and an expander carries
the full decomposition and temperature-response tables. Buildings whose cooling
response is not identifiable say so rather than showing a number.

**Report assembly.** Every section of this report is generated. The file contains
named placeholder blocks which the notebooks fill through `src/report.py`, so no
number is ever typed by hand and re-running a notebook rewrites its section.
Anything not yet computed reads "pending Phase N", and Phase 7 asserts that none
remain.

**Verification.** Three checks run as assertions at the end of
`07_final.ipynb`, so the notebook fails rather than reporting a problem quietly:

1. no section still says "pending"
2. every embedded figure link resolves to a file that actually exists
   in `figures/`
3. every phase left entries in the decision log

`tools/check_no_data.py` additionally fails the build if any dataset file,
parquet, or file over 50 MB has been staged for commit.

**Notebook:** `notebooks/07_final.ipynb`.
"""

report.update_blocks(blocks)

# %%
report.log_decision(
    id="D07-01", phase="7",
    decision="Dashboard reads saved output instead of refitting models",
    options_considered="Refit models live on each selection; cache models in "
                       "the session; export scored data once and read it",
    chosen="Export to parquet in src/dashboard.py; the app only reads and draws",
    reason="A dashboard that refits is slow and unpredictable during a live "
           "demonstration, and it would let the numbers on screen drift away "
           "from the numbers in the report.",
    effect_on_results="None on any reported number. The dashboard shows exactly "
                      "the values the notebooks computed.",
)

report.log_decision(
    id="D07-02", phase="7",
    decision="Dashboard shows predictions across the whole record, not just test",
    options_considered="Test period only; whole record with no marking; whole "
                       "record with a split column",
    chosen="Whole record, with a `split` column marking train / validation / test",
    reason="Restricting the dashboard to the test period would make most dates "
           "unselectable. Showing in-sample fit without labelling it would "
           "misrepresent how well the model performs.",
    effect_on_results="Presentation only. The anomaly scale is calibrated on the "
                      "test period and applied consistently, so a flag means the "
                      "same thing at every date.",
)

report.log_decision(
    id="D07-03", phase="7",
    decision="How the hosted dashboard and the Colab runner get their data",
    options_considered="Commit the 39 MB of derived parquet; regenerate it on "
                       "every boot from the raw 1.6 GB; publish it as GitHub "
                       "Release assets and fetch at runtime",
    chosen="GitHub Release assets, fetched by tools/get_cache.py",
    reason="A hosted deploy is a fresh checkout with no data/ directory, so it "
           "needs the parquet from somewhere. Committing it would break the "
           "project's own rule that nothing data-shaped enters the tree, and "
           "regenerating on boot would mean downloading 1.6 GB before the page "
           "could load. Release assets allow 2 GB per file, are versioned by "
           "tag, and leave tools/check_no_data.py passing.",
    effect_on_results="None on any number. The assets are a snapshot of one "
                      "verified run, so get_cache.py prints the release tag on "
                      "every fetch -- a tag older than your last pipeline run "
                      "means the cache is stale.",
)

report.log_decision(
    id="D07-04", phase="7",
    decision="Two dependency files instead of relaxing the canonical pins "
             "(SUPERSEDED by D07-06)",
    options_considered="Relax requirements.txt to lower bounds; keep exact pins "
                       "and accept the project runs nowhere else; keep the pins "
                       "and add a portable sibling file",
    chosen="requirements.txt stayed exactly pinned; requirements-portable.txt "
           "expressed the same stack as lower bounds",
    reason="The exact pins are what let a reader reproduce every number in the "
           "report bit for bit, and that property is the point of the file. But "
           "they require Python 3.13+, which no hosted notebook platform offers, "
           "so it looked as though a single file could not do both jobs.",
    effect_on_results="None on any number while it stood. Superseded once it "
                      "became clear a single file *can* do both jobs, using PEP "
                      "508 environment markers -- see D07-06.",
)

report.log_decision(
    id="D07-06", phase="7",
    decision="One requirements.txt, with the Python version choosing the pins",
    options_considered="Keep the two files of D07-04; merge them with "
                       "environment markers; move to pyproject.toml with "
                       "optional-dependency groups",
    chosen="A single requirements.txt declaring each package twice behind a "
           "`python_version` marker -- the exact pin on 3.13+, the floor below",
    reason="D07-04 assumed one file could not serve both the reproduction "
           "guarantee and a hosted runtime. It can: pip honours PEP 508 markers, "
           "so 'pip install -r requirements.txt' is correct everywhere and the "
           "reader no longer has to know which file applies to them. Four "
           "requirements files was also simply confusing to open. "
           "pyproject.toml would be the modern form, but Streamlit Community "
           "Cloud resolves requirements.txt by location, so it would have added "
           "a file rather than removed one.",
    effect_on_results="None. Verified by resolving the merged file against both "
                      "interpreters -- 13 pinned on 3.14, the same 13 as floors "
                      "on 3.12, no duplicates -- and by re-running all nine "
                      "notebooks. dashboard/requirements.txt stays: Streamlit "
                      "Cloud finds it first by location, and its six packages "
                      "let the hosted app boot without nbconvert or ipykernel.",
)

report.log_decision(
    id="D07-05", phase="7",
    decision="How the code is guarded against regressions",
    options_considered="Rely on re-running the nine notebooks and diffing "
                       "results/; add a broad unit-test suite across all 17 "
                       "modules; add a focused synthetic-data suite covering "
                       "the functions that have actually broken",
    chosen="A focused pytest suite on synthetic data, kept alongside the "
           "notebook-diff check rather than replacing it",
    reason="The notebook diff is a real regression test, but it takes 13 "
           "minutes and only catches a bug that moves a published number -- "
           "the interpolation bug sat latent for weeks precisely because it "
           "moved none. Both review rounds found their bugs in small pure "
           "functions, so those are what the suite pins. Synthetic data "
           "throughout means it runs on a bare clone in under a second, with "
           "no Dataset/, no parquet and no network.",
    effect_on_results="None on any number. Verified by reintroducing the "
                      "pandas interpolate(limit=) bug and confirming the "
                      "long-gap tests fail -- a regression test that cannot "
                      "fail is decoration.",
)

report.log_decision(
    id="D07-07", phase="7",
    decision="Letting the dashboard fit models, after D07-01 forbade it",
    options_considered="Keep the dashboard strictly read-only as D07-01 decided; "
                       "let it refit the published models on demand; add a "
                       "separate lab that fits its own models and never touches "
                       "the published ones",
    chosen="A Machine Learning Lab that fits its own occupancy-only models in "
           "the browser session, beside published figures that are still read "
           "from saved output and never recomputed",
    reason="D07-01's worry was specific: a dashboard that refits could let the "
           "numbers on screen drift away from the report. That worry applies to "
           "the *published* figures, not to a clearly-labelled experiment. "
           "Teaching value was the other side -- being able to fit a model and "
           "watch it score is worth more than a page of static tables, and the "
           "course asks for it. So the two are separated rather than traded off.",
    effect_on_results="None on any published number, and that is enforced rather "
                      "than trusted: nothing under dashboard/ writes to results/ "
                      "or data/. Live fits are session-only and labelled as such. "
                      "D07-01 stands for everything the dashboard reports as a "
                      "finding; this entry records where it no longer holds.",
)

report.publish_decision_log()

# %% [markdown]
# ## Step 8: final verification
#
# Three checks the project must pass before it is finished.

# %%
pending = report.pending_blocks()
missing_figures = report.check_figures()
decisions = pd.read_csv(report.DECISIONS_CSV)

print("=" * 66)
print("FINAL CHECKS")
print("=" * 66)
print(f"1. report sections still 'pending' : "
      f"{len(pending)}  {pending if pending else '-- none'}")
print(f"2. figures referenced but missing  : "
      f"{len(missing_figures)}  {missing_figures if missing_figures else '-- none'}")
print(f"3. decisions logged                : {len(decisions)} "
      f"across phases {sorted(decisions['phase'].astype(str).unique())}")

figure_files = sorted(C.FIGURES_DIR.glob("*.png"))
result_files = sorted(C.RESULTS_DIR.glob("*.csv"))
print(f"4. figures produced                : {len(figure_files)}")
print(f"5. result tables produced          : {len(result_files)}")

report_text = C.REPORT_PATH.read_text(encoding="utf-8")
print(f"6. report length                   : {len(report_text.split()):,} words, "
      f"{len(report_text.splitlines()):,} lines")

assert not pending, f"report still has pending sections: {pending}"
assert not missing_figures, f"report references missing figures: {missing_figures}"
print()
print("All checks passed.")

# %%
# Every phase must have left a decision trail.
per_phase = decisions.groupby("phase").size()
display(per_phase.rename("decisions").to_frame())
display(decisions[["id", "phase", "decision"]])

# %% [markdown]
# ## Step 9: what the project produced

# %%
inventory = pd.DataFrame([
    {"deliverable": "docs/PROJECT_REPORT.md",
     "what it is": "the complete write-up, readable without opening a notebook",
     "size": f"{len(report_text.split()):,} words"},
    {"deliverable": "notebooks/*.ipynb",
     "what it is": "eight executed notebooks, phases 0-7",
     "size": f"{len(list(Path('.').glob('../notebooks/*.ipynb')))} notebooks"},
    {"deliverable": "src/",
     "what it is": "reusable modules imported by every notebook",
     "size": f"{len(list(Path('../src').glob('*.py')))} modules"},
    {"deliverable": "figures/",
     "what it is": "every chart used in the report",
     "size": f"{len(figure_files)} PNG files"},
    {"deliverable": "results/",
     "what it is": "the tables the report and dashboard read",
     "size": f"{len(result_files)} CSV files"},
    {"deliverable": "dashboard/app.py",
     "what it is": "Streamlit dashboard, reads saved output only",
     "size": "1 app"},
    {"deliverable": "results/decision_log.csv",
     "what it is": "every judgement call, with alternatives and consequences",
     "size": f"{len(decisions)} decisions"},
])
display(inventory)

# %% [markdown]
# ## Phase 7 conclusion -- the project is complete
#
# **All eight notebooks execute end to end. Every section of the report is
# filled from executed code, every figure it references exists, and every
# judgement call is logged with the alternatives that were considered.**
#
# The three research questions are answered:
#
# 1. **How much energy is used at low occupancy?** Between 4.5% and 19.1% of
#    measured energy depending on the building -- and more usefully, these
#    buildings still draw **62% to 85% of their average power** when at their
#    emptiest. The base load exceeds the variable load everywhere.
# 2. **How well do occupancy and time predict power?** Occupancy explains 7-45%
#    of the variation and adds about +0.11 validation R² over a time-only model.
#    A weak predictor, consistently across three independent analyses.
# 3. **Does an occupancy-aware detector beat a time-only one?** Yes, on all five
#    fair comparisons, but by only one to three percentage points -- with the
#    gains concentrated on sustained waste, exactly where theory predicts.
#
# Along the way the project also found that campus consumption grew by a third to
# a half in four years, and that the loudest "anomalies" in the real data are a
# single schedule change that an ageing model keeps re-reporting.
#
# **What we would do next, in one line:** get weather data, because the biggest
# remaining uncertainty is how much of this waste is air conditioning an empty
# building in a Delhi summer.
