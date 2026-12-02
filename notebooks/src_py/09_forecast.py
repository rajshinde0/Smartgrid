"""Phase 9 — a one-day-ahead forecast of low-occupancy energy."""

# %% [markdown]
# # What can we say about tomorrow's waste?
#
# A facilities manager must decide where to look before tomorrow's meter readings
# arrive. We forecast the measured electricity used during low occupancy. Some of
# that electricity powers essential equipment, so the estimate is a screening
# measure, and identifying avoidable consumption still requires a site inspection.
#
# This is a historical replay. Each forecast is issued after the previous local
# day. The saved low-occupancy flag fixes the campus study's definition for this
# replay. Its percentile was originally estimated from the entire record.

# %%
import sys
from pathlib import Path

root = next(p for p in (Path.cwd(), *Path.cwd().parents) if (p / "src/forecast.py").is_file())
sys.path.insert(0, str(root))

import matplotlib.pyplot as plt
import pandas as pd
from IPython.display import Markdown, display
from src import config as C, dashboard as D, forecast as F, report as R, viz

viz.setup_style()
buildings = D.available_buildings()
if not buildings:
    raise FileNotFoundError("Phase 9 requires the scored dashboard parquet files.")
runs = {b: F.run_building(b, pd.read_parquet(D.dashboard_path(b))) for b in buildings}

# %% [markdown]
# ## Which days count?
#
# A covered day can have zero qualifying energy. A day lost to a meter outage
# has an unknown target. The coverage table counts both exclusions due to the
# meter and later exclusions due to missing forecast history. Partial days above
# the coverage threshold contribute only the energy actually observed.

# %%
coverage = pd.DataFrame([dict(r.coverage, forecast_date=r.forecast_date,
                              forecast_kwh=r.forecast_kwh, forecast_status=r.forecast_status,
                              selected_model=r.selected_model, ridge_alpha=r.ridge_alpha)
                         for r in runs.values()])
display(coverage)

# %% [markdown]
# ## Can a fitted model improve on yesterday or last week?
#
# All four candidates use identical evaluation dates within each building.
# Weekday, month and the campus calendar are known before the target day.
# Historical features end on the preceding day. A gap keeps its place on the
# calendar, so the last available reading cannot impersonate yesterday.
#
# Ridge selects its penalty using expanding training folds. The forest has a
# fixed configuration. Validation MAE selects among both fitted models and both
# baselines. The later test period measures how this decision would have fared.
# A test day's realized energy can enter the next day's history.

# %%
def collect(attribute):
    frames = [getattr(r, attribute) for r in runs.values()]
    populated = [f for f in frames if not f.empty]
    return pd.concat(populated, ignore_index=True) if populated else frames[0].copy()


scores = collect("scores")
daily = collect("predictions")
importance = collect("importance")
is_baseline = scores["model"].isin(F.BASELINES)

# A day can be fully covered by the meter and still contain no qualifying
# low-occupancy energy. The share of such days governs how every error below
# should be read, so it is reported as a result rather than left implicit: on a
# target that is mostly zero, a small mean absolute error is cheap to achieve
# and "carry yesterday forward" is a strong rule rather than a straw man.
observed = daily.drop_duplicates(["building", "date"])
zero_share = (observed.groupby("building")["actual_kwh"]
              .agg(evaluated_days="size",
                   zero_waste_day_pct=lambda s: round(100 * float(s.eq(0).mean()), 1))
              .reset_index())
coverage = coverage.merge(zero_share, on="building", how="left")
# A building whose target never leaves zero cannot be scored: its MAE is 0.00
# for every candidate, which reads as a perfect forecast and is nothing of the
# kind. Name those separately instead of ranking them.
degenerate = sorted(zero_share.loc[zero_share["zero_waste_day_pct"] == 100, "building"])

tables = {
    "forecast_scores": scores.loc[~is_baseline],
    "baselines": scores.loc[is_baseline],
    "forecast_daily": daily,
    "feature_importance": importance,
    "coverage": coverage,
}
for suffix, table in tables.items():
    path = C.RESULTS_DIR / f"phase9_{suffix}.csv"
    table.to_csv(path, index=False)
    print(path.name, len(table), "rows")
display(scores)

# %% [markdown]
# ## Where does the forecast follow the meter?
#
# Each panel shows held-out daily energy and the prediction from that building's
# validation-selected candidate. Breaks identify missing evaluation dates.
# An unavailable forecast gets its own panel so coverage loss stays visible.

# %%
fig, axes = plt.subplots(len(buildings), 1, figsize=(11, 2.1 * len(buildings)),
                         squeeze=False, layout="constrained")
for b, ax in zip(buildings, axes.flat):
    r = runs[b]
    ax.set_title(b.replace("_", " "), loc="left")
    if r.selected_model is None:
        ax.text(.5, .5, r.forecast_status, transform=ax.transAxes, ha="center")
        ax.set_axis_off()
        continue
    series = r.predictions.loc[r.predictions.model == r.selected_model].set_index("date").asfreq("D")
    ax.plot(series.index, series.actual_kwh, color=viz.INK, lw=1, marker=".", ms=2, label="Measured")
    ax.plot(series.index, series.predicted_kwh, color=viz.color_for(b), lw=1,
            ls="--", marker=".", ms=2, label=r.selected_model)
    ax.set_ylabel("kWh/day")
    ax.legend(loc="upper right", ncol=2)
viz.save_fig(fig, "phase9_forecast_vs_actual")

# %%
selected = scores.loc[scores.selected == True].copy()
ranked = selected.dropna(subset=["skill"]).sort_values("skill", kind="stable")
fig, ax = plt.subplots(figsize=(9, 4.5), layout="constrained")
ax.barh(ranked.building.str.replace("_", " "), ranked.skill,
        color=[viz.color_for(b) for b in ranked.building])
ax.axvline(0, color=viz.INK, lw=.9)
ax.set_xlabel("Skill relative to seasonal naive")
ax.set_title("Held-out skill of the validation-selected forecast", loc="left")
viz.save_fig(fig, "phase9_skill_by_building")

# %% [markdown]
# ## What should the next shift do with this forecast?
#
# Positive skill means smaller mean absolute error than copying the same weekday
# last week. Zero seasonal-naive error makes the ratio undefined. Report that
# case separately from a building whose meter coverage prevents evaluation.
# The date in the forecast is the day after the archive ends.

# %%
method = (
    f"Daily waste is observed kWh during the published low-occupancy intervals. "
    f"A local day needs at least {F.MIN_INTERVALS} usable ten-minute readings. "
    "We assume the published full-record occupancy cutoff was known. Missing days "
    "remain gaps. The predictors are yesterday and last week's waste, trailing "
    "weekly and four-week means, cyclical weekday and month, and vacation status. "
    "At least half of each rolling window must be observed. All historical inputs "
    "precede the forecast date. Partial-day energy is left unscaled.\n\n"
    "Each building has chronological training, validation and test partitions. "
    "Ridge uses training-fold standardization and time-series cross-validation. "
    "Validation MAE selects among Ridge, a seeded random forest, persistence "
    "and seasonal naive. Test results measure rolling next-day predictions with "
    "fixed model parameters. No next-day weather observation enters the forecast."
)
benchmark = scores.pivot(index="building", columns="model", values="mae_kwh")
comparisons = []
for name in ("Ridge", "Random forest"):
    if name not in benchmark:
        continue
    better = benchmark[name] < benchmark[["Persistence", "Seasonal naive"]].min(axis=1)
    others = ", ".join(benchmark.index[~better].str.replace("_", " "))
    comparisons.append(f"{name} beat both baselines on test MAE for {better.sum()} of "
                       f"{len(better)} evaluated buildings. Ties or higher errors occurred for {others or 'none'}.")
winners = selected.model.value_counts()
summary = "Validation selections: " + ", ".join(f"{m} ({n})" for m, n in winners.items()) + "."

# The reader needs this before the table, not after it.
scorable = zero_share.loc[zero_share.zero_waste_day_pct < 100].sort_values(
    "zero_waste_day_pct", ascending=False)
zero_note = (
    "**How to read these errors.** The target is zero on "
    + ", ".join(f"{r.building.replace('_', ' ')} {r.zero_waste_day_pct:.0f}%"
                for r in scorable.itertuples())
    + " of evaluated days. A mostly-zero series makes a small mean absolute error "
    "cheap, and makes persistence -- carry yesterday's value forward -- a strong "
    "rule rather than a straw man, which is why validation selected it for every "
    "building. Read the skill column as improvement over copying the same weekday "
    "last week, not as evidence that a regression found a mechanism."
)
degenerate_note = (
    "Excluded from ranking: "
    + ", ".join(b.replace("_", " ") for b in degenerate)
    + ". No day in the evaluation window carries qualifying low-occupancy energy, "
    "so every candidate scores an identical zero error. That is an absence of "
    "measurable waste, not a perfect forecast."
) if degenerate else ""
if selected.empty:
    summary = "No building had enough history for chronological evaluation."
unranked = coverage.loc[~coverage.building.isin(ranked.building), "building"].tolist()
future = coverage.dropna(subset=["forecast_kwh"])
ranking_note = "The last available forecasts tie, so they cannot prioritize buildings." if (
    len(future) > 1 and future.forecast_kwh.nunique() == 1) else (
    "Use the dated forecasts alongside each building's test MAE when prioritizing inspections.")
conclusion = f"{summary} {ranking_note} These estimates quantify low-occupancy demand; an audit must establish avoidability."
result_text = "\n\n".join([
    summary, zero_note, *([degenerate_note] if degenerate_note else []), *comparisons,
    R.md_table(scores[["building", "model", "n_test", "mae_kwh", "rmse_kwh", "r2", "skill"]]),
    R.figure("phase9_forecast_vs_actual", "Daily measured and forecast low-occupancy energy",
             "Each building uses its validation-selected model. Gaps denote missing evaluation dates."),
    R.figure("phase9_skill_by_building", "Selected forecast skill relative to seasonal naive",
             "Positive values indicate smaller held-out MAE. Buildings without a defined skill: "
             + (", ".join(unranked) or "none") + "."),
    R.md_table(coverage[["building", "days_available", "days_dropped_coverage", "days_dropped_history",
                         "days_eligible", "days_with_low_occupancy", "zero_waste_day_pct", "forecast_date", "forecast_kwh", "forecast_status"]]),
    ranking_note,
])
display(Markdown(result_text))

# %% [markdown]
# ## Publish the evidence
#
# The report writer fills named sections and maintains the decision log. The
# forecast uses the existing waste definition; only the predictive question is new.

# %%
R.log_decision(id="D09-01", phase="9", decision="Define daily waste and minimum coverage",
               options_considered="Scale partial days, treat gaps as zero, or retain measured energy on covered days",
               chosen=f"Sum observed kWh under the published occupancy flag on days with at least {F.MIN_INTERVALS} intervals",
               reason="Preserve the measured target and separate meter outages from observed zero waste.",
               effect_on_results=f"Coverage excluded {coverage.days_dropped_coverage.sum()} building-days; "
                                 f"{coverage.days_eligible.sum()} building-days had targets and complete forecast predictors.")
R.log_decision(id="D09-02", phase="9", decision="Admit past waste as a forecast predictor",
               options_considered="Retain the explanatory model's feature restrictions or use past waste",
               chosen="Use exact calendar lags and trailing means ending before the forecast date.",
               reason="Phase 4 asks how schedule and occupancy explain power. Lagged power would absorb that "
                      "signal and compromise the base-load intercept. Phase 9 asks what happens tomorrow. "
                      "Past waste is available then, and the forecast makes no causal attribution.",
               effect_on_results=summary + " " + " ".join(comparisons))
report_text = C.REPORT_PATH.read_text(encoding="utf-8")
required = ("method_phase9", "results_phase9", "conclusion", "decision_log")
missing = [k for k in required if any(f"<!-- {side}:{k} -->" not in report_text for side in ("BEGIN", "END"))]
if missing:
    print("Report publication pending skeleton markers:", ", ".join(missing))
else:
    block = report_text.split("<!-- BEGIN:conclusion -->", 1)[1].split("<!-- END:conclusion -->", 1)[0]
    before, heading, future_scope = block.partition("#### Future scope")
    if not heading:
        raise ValueError("Conclusion is missing its Future scope heading")
    before = before.partition("#### Next-day waste forecasting")[0].rstrip()
    amended = f"{before}\n\n#### Next-day waste forecasting\n\n{conclusion}\n\n{heading}{future_scope}"
    R.update_block("method_phase9", "#### Next-day waste forecast: target and evaluation\n\n" + method)
    R.update_block("results_phase9", "#### Next-day waste forecast: held-out results\n\n" + result_text)
    R.update_block("conclusion", amended)
    R.publish_decision_log()
    missing_figures = R.check_figures()
    if missing_figures:
        raise FileNotFoundError(missing_figures)
    print("Published forecast sections, conclusion and decision log. Figure references verified.")
