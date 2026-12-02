"""Read-only view of the published Phase 9 next-day forecasts."""

import altair as alt
import pandas as pd
import streamlit as st

import charts


def daily_chart(rows):
    # A missing test date must interrupt both traces, even when the two
    # measurements either side of the gap happen to be equal.
    points = rows[["date", "actual_kwh", "predicted_kwh"]].copy()
    points["date"] = pd.to_datetime(points["date"])
    points = points.sort_values("date")
    points["segment"] = points["date"].diff().gt(pd.Timedelta(days=1)).cumsum()
    points["day"] = points["date"].dt.strftime("%d %b %Y")
    points["date"] = charts.wall_clock(pd.DatetimeIndex(points["date"]))
    points = points.rename(columns={"actual_kwh": "Measured", "predicted_kwh": "Forecast"})
    series = points.melt(id_vars=["date", "day", "segment"], var_name="Series", value_name="kWh")
    return alt.Chart(series).mark_line(point=True, clip=True).encode(
        x=alt.X("date:T", title="Test date (campus time)", scale=alt.Scale(type="utc"),
                axis=alt.Axis(format="%d %b", tickCount=5, labelOverlap=True)),
        y=alt.Y("kWh:Q", title="Low-occupancy energy (kWh/day)"),
        detail="segment:N",
        color=alt.Color("Series:N", scale=alt.Scale(domain=["Measured", "Forecast"],
                                                    range=["#22624d", "#aa5728"]),
                        legend=alt.Legend(orient="bottom", title=None)),
        strokeDash=alt.StrokeDash("Series:N", legend=None),
        tooltip=[alt.Tooltip("day:N", title="Campus date"), "Series:N", alt.Tooltip("kWh:Q", format=".2f")],
    ).properties(height=290).interactive()


@st.fragment
def render(building, data, results):
    st.subheader("Next-day waste forecast")
    required = ("forecast_scores", "forecast_baselines", "forecast_daily",
                "forecast_importance", "forecast_coverage")
    if any(key not in results for key in required):
        st.info("Phase 9 has not been run here or its published tables are incomplete. "
                "Run `python tools/build_and_run.py 09_forecast` to generate them.")
        return
    coverage = results["forecast_coverage"]
    match = coverage.loc[coverage["building"] == building]
    if match.empty:
        st.info("The published forecast tables have no entry for this building.")
        return
    row = match.iloc[0]
    scores = pd.concat([results["forecast_baselines"], results["forecast_scores"]], ignore_index=True)
    scores = scores.loc[scores["building"] == building]
    selected = row["selected_model"]
    winner = scores.loc[scores["model"] == selected]
    if pd.notna(row["forecast_kwh"]) and not winner.empty:
        day = pd.Timestamp(row["forecast_date"])
        mae = winner.iloc[0]["mae_kwh"]
        st.markdown(f"For **{day:%d %B %Y}**, the day after the recorded period, **{selected}** "
                    f"predicts **{row['forecast_kwh']:.2f} kWh** of low-occupancy energy "
                    f"with a mean absolute test error of **{mae:.2f} kWh/day**.")
    else:
        st.info(f"Next-day forecast unavailable. {row['forecast_status']}.")
    if row["days_with_low_occupancy"] == 0 and row["days_covered"] > 0:
        st.caption("No covered day contained a qualifying low-occupancy interval. "
                   "The recorded target is zero throughout.")
    if winner.empty:
        st.caption(f"Days passing meter coverage: {row['days_covered']:,}. "
                   f"Days with enough coverage and lag history for evaluation: {row['days_eligible']:,}.")
        return

    st.markdown("#### Measured and forecast energy")
    candidates = scores["model"].tolist()
    model = st.selectbox("Model to plot", candidates, index=candidates.index(selected),
                         key=f"forecast_trace_{building}")
    history = results["forecast_daily"]
    trace = history.loc[(history["building"] == building) & (history["model"] == model)]
    if trace.empty:
        st.info("Daily predictions are unavailable for this model.")
    else:
        st.altair_chart(daily_chart(trace), width="stretch")
    st.caption("The chart covers the published test period. Breaks mark dates without an eligible target or history.")

    st.markdown("#### Skill against last week")
    st.caption("Positive skill means lower test MAE than copying the same weekday last week. "
               "Selection uses validation MAE. Skill is undefined when the weekly baseline has zero error.")
    labels = {"model": "Model", "validation_mae_kwh": "Validation MAE (kWh)",
              "mae_kwh": "Test MAE (kWh)", "rmse_kwh": "Test RMSE (kWh)", "r2": "Test R²",
              "skill": "Test skill", "n_test": "Test days"}
    st.dataframe(scores[list(labels)].rename(columns=labels), hide_index=True, width="stretch")

    st.markdown("#### Feature importance")
    weights = results["forecast_importance"]
    weights = weights.loc[weights["building"] == building]
    if weights.empty:
        st.info("Feature weights are unavailable for this building.")
        return
    fitted_model = st.radio("Fitted model", weights["model"].unique().tolist(),
                            horizontal=True, key=f"forecast_weights_{building}")
    values = weights.loc[weights["model"] == fitted_model, ["feature", "value"]]
    values = values.sort_values("value", key=lambda x: x.abs(), ascending=False)
    if fitted_model == "Ridge":
        label = "Coefficient (kWh per training SD)"
        st.caption("Ranked by absolute coefficient. The sign gives the direction of the prediction change "
                   "for a one-standard-deviation increase with other predictors held fixed.")
    else:
        label = "Share of impurity reduction"
        st.caption("Larger values identify predictors that contributed more to reducing squared error "
                   "in the forest’s training splits.")
    st.dataframe(values.rename(columns={"feature": "Predictor", "value": label}), hide_index=True, width="stretch")
