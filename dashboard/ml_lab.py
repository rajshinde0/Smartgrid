"""Interactive experiments on the dashboard's scored ten-minute readings."""

import altair as alt
import pandas as pd
import streamlit as st
from sklearn.ensemble import RandomForestRegressor

from src import config as C
from src import models


def fit_experiment(train, test, model_name):
    if model_name == "Linear regression":
        model = models.fit_model_a(train)["model"]
    else:
        model = RandomForestRegressor(
            n_estimators=50, max_depth=10, min_samples_leaf=5, random_state=C.SEED
        ).fit(train[["occupancy"]], train["power_w"])

    prediction = model.predict(test[["occupancy"]])
    scores = models.metrics(test["power_w"], prediction)
    power = pd.DataFrame({
        "Measured": test["power_w"] / 1000,
        "Predicted": prediction / 1000,
    }, index=test.index)
    first_week_end = test.index[0].normalize() + pd.DateOffset(days=7)
    return scores, power.loc[power.index < first_week_end]


def power_chart(power, selected=None):
    # Use campus wall time on a UTC scale so the browser's timezone cannot
    # shift the ticks. Split each trace wherever a meter reading is missing.
    points = power.copy()
    series = list(points.columns)
    points["Time"] = points.index.tz_localize(None).tz_localize("UTC")
    points["Local time"] = points.index.strftime("%d %b %Y %H:%M")
    points["segment"] = points.index.to_series().diff().gt(pd.Timedelta(minutes=10)).cumsum()
    points = points.melt(id_vars=["Time", "Local time", "segment"], var_name="Series", value_name="kW")
    chart = alt.Chart(points).mark_line(point=len(power) < 3, clip=True).encode(
        x=alt.X("Time:T", title="Campus time (IST)", scale=alt.Scale(type="utc"),
                axis=alt.Axis(tickCount=4, format="%H:%M" if selected is not None else "%d %b",
                              labelOverlap=True, labelFlush=True)),
        y=alt.Y("kW:Q", title="Power (kW)"),
        color=alt.Color("Series:N", scale=alt.Scale(domain=series, range=["#22624d", "#3477ae", "#ad662e"][:len(series)]),
                        legend=alt.Legend(orient="bottom", columns=1, title=None)),
        strokeDash=alt.StrokeDash("Series:N", legend=None),
        detail="segment:N",
        tooltip=["Local time:N", "Series:N", alt.Tooltip("kW:Q", format=".2f")],
    )
    if selected is not None:
        marker = alt.Chart(points[points["Local time"] == selected.strftime("%d %b %Y %H:%M")].head(1))
        chart += marker.mark_rule(color="#973f37", strokeDash=[3, 3]).encode(x="Time:T")
    st.altair_chart(chart.properties(height=255), width="stretch")


def predict_power(building, train, results):
    coefficients = results.get("model_a")
    if coefficients is not None:
        coefficients = coefficients.loc[coefficients["building"] == building]
    if train.empty or coefficients is None or coefficients.empty:
        st.info("The saved regression or its training readings are unavailable.")
    else:
        row = coefficients.iloc[0]
        base = row["a: base load (kW)"]
        slope = row["b: watts per occupant"] / 1000
        devices = train["occupancy"]
        low, high = int(devices.min()), int(devices.max())
        count = low
        if low < high:
            count = st.slider("WiFi device count", low, high, int(devices.median()), key=f"devices_{building}")
        prediction = base + slope * count
        st.metric("Predicted power", f"{prediction:.2f} kW")
        st.caption(f"{base:.2f} kW + ({count} devices × {slope:.4f} kW/device) = {prediction:.2f} kW")

        sample = train.sample(min(600, len(train)), random_state=C.SEED)
        sample = pd.DataFrame({"Devices": sample["occupancy"], "Power": sample["power_w"] / 1000})
        axes = dict(x=alt.X("Devices:Q", title="WiFi devices"), y=alt.Y("Power:Q", title="Power (kW)"))
        dots = alt.Chart(sample).mark_circle(color="#22624d", opacity=.24, size=26).encode(**axes)
        line = pd.DataFrame({"Devices": [low, high], "Power": [base + slope * low, base + slope * high]})
        fit = alt.Chart(line).mark_line(color="#204737", strokeWidth=3).encode(**axes)
        point = alt.Chart(pd.DataFrame({"Devices": [count], "Power": [prediction]}))
        point = point.mark_circle(color="#ae4b1a", size=140, stroke="white").encode(**axes)
        st.altair_chart((dots + fit + point).properties(height=240), width="stretch")
        st.caption("Each green dot is a training reading. The orange point is your estimate on the fitted line.")

    st.markdown("#### Published model comparison")
    scores = results.get("model_scores")
    if scores is None or scores.loc[scores["building"] == building].empty:
        st.info("Published model scores are unavailable for this building.")
        return
    columns = {"model": "Model", "test MAE kW": "MAE (kW)", "test RMSE kW": "RMSE (kW)", "test R2": "R²"}
    table = scores.loc[scores["building"] == building, list(columns)].sort_values("test MAE kW")
    st.caption("Ranked by mean absolute error on held-out data. Lower MAE means smaller typical power errors.")
    st.dataframe(table.rename(columns=columns), hide_index=True, width="stretch")
    st.caption("Models E and F use test readings with weather data. Their test sample is smaller.")


def train_live(building, train, test):
    st.write("Fit an occupancy-only model on earlier readings and evaluate its power estimates on later readings.")
    if len(train) < 2 or len(test) < 2:
        st.info("Training needs at least two usable readings in each partition.")
        return
    for label, frame in (("Training", train), ("Test", test)):
        st.caption(f"{label} · {frame.index[0]:%d %b %Y} – {frame.index[-1]:%d %b %Y} · {len(frame):,} readings")
    model_name = st.radio("Model", ["Linear regression", "Random forest"], horizontal=True)
    if model_name == "Random forest":
        st.caption("50 trees · maximum depth 10 · minimum 5 readings per leaf")
    runs = st.session_state.setdefault("ml_runs", {})
    key = (building, model_name)
    if st.button("Train model", type="primary"):
        with st.spinner(f"Fitting {model_name.lower()}…"):
            runs[key] = fit_experiment(train, test, model_name)
    if key in runs:
        scores, preview = runs[key]
        st.markdown(f"#### Live test results · {model_name}")
        mae, rmse, r2 = st.columns(3)
        mae.metric("Mean absolute error", f"{scores['MAE_w'] / 1000:.2f} kW")
        rmse.metric("Root mean squared error", f"{scores['RMSE_w'] / 1000:.2f} kW")
        r2.metric("R²", f"{scores['R2']:.3f}")
        st.caption("Scores cover the entire test partition. The chart shows its first seven calendar days.")
        power_chart(preview)


def investigate(building, data, window, start, end):
    source = window
    dates = f"{start:%d %b %Y} – {end:%d %b %Y}" if start else ""
    if not window["band"].eq("ANOMALY").any():
        st.info(f"No anomaly flags in the selected window ({dates})." if dates else
                "Select dates in the sidebar or search the full test period.")
        if not st.checkbox("Search full test period", key=f"search_{building}_{start}_{end}"):
            return
        source = data.loc[data["split"] == "test"]
        if source.empty:
            st.info("There are no test readings for this building.")
            return
        dates = f"{source.index.min():%d %b %Y} – {source.index.max():%d %b %Y}"
    flags = source.loc[source["band"] == "ANOMALY"].sort_values("z", ascending=False)
    if flags.empty:
        st.info(f"No anomaly flags in the full test period ({dates}).")
        return
    st.caption(f"{len(flags):,} flagged readings · {dates} · highest anomaly score first")
    stamp = st.selectbox("Flagged timestamp (IST)", flags.index.to_list(),
                         format_func=lambda t: t.strftime("%d %b %Y · %H:%M"))
    reading = flags.loc[stamp]
    expected = reading["expected_w"] / 1000
    measured = reading["power_w"] / 1000
    st.write(f"At **{stamp:%H:%M IST}**, {reading['occupancy']:.0f} devices were connected. "
             f"The meter recorded **{measured:.2f} kW** against an expected **{expected:.2f} kW**.")
    excess, score = st.columns(2)
    excess.metric("Excess power", f"{reading['residual_w'] / 1000:.2f} kW")
    score.metric("Anomaly score", f"{reading['z']:.2f}")
    span = pd.Timedelta(hours=6)
    columns = {"power_w": "Measured", "expected_time_only_w": "Time only", "expected_w": "Time + occupancy"}
    context = data.loc[stamp - span:stamp + span, list(columns)].rename(columns=columns) / 1000
    power_chart(context, stamp)
    st.caption("The dashed vertical line marks the selected reading. A flag identifies a candidate for investigation.")


@st.fragment
def render(building, data, window, start, end, results):
    st.subheader("Machine Learning Lab")
    activity = st.radio("Activity", ["Predict & compare", "Train live", "Investigate anomalies"], horizontal=True)
    if activity == "Investigate anomalies":
        investigate(building, data, window, start, end)
        return
    values = data[["occupancy", "power_w"]]
    train = values.loc[data["split"] == "train"].dropna()
    if activity == "Predict & compare":
        predict_power(building, train, results)
    else:
        test = values.loc[data["split"] == "test"].dropna()
        train_live(building, train, test)
