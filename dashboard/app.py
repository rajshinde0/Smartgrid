"""SMARTGRID-X dashboard.

    streamlit run dashboard/app.py

Published findings use the scored parquet and results tables. The ML lab can
also fit a separate occupancy-only model on demand for the current session.

If the parquet files are missing, run this first:

    python -c "import sys; sys.path.insert(0, '.'); from src import dashboard; dashboard.export_all()"
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
# Streamlit puts the script's own directory on sys.path, but nothing else does
# -- so say it explicitly rather than depending on the runner.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src import config as C          # noqa: E402
from src import dashboard as D       # noqa: E402

import bootstrap                     # noqa: E402  (dashboard/bootstrap.py)
import campus                        # noqa: E402
import charts                        # noqa: E402
import forecast as forecast_page     # noqa: E402
import formulas                      # noqa: E402
import ml_lab                        # noqa: E402

st.set_page_config(page_title="SMARTGRID-X", page_icon="⚡", layout="wide")


# ---------------------------------------------------------------------------
# Loading -- cached so moving a slider does not re-read 170,000 rows
# ---------------------------------------------------------------------------
@st.cache_data(show_spinner=False)
def load_building(building: str) -> pd.DataFrame:
    return pd.read_parquet(D.dashboard_path(building))


@st.cache_data(show_spinner=False)
def load_results() -> dict[str, pd.DataFrame]:
    wanted = {
        "hourly": "phase1_mean_power_by_hour.csv",
        "headline": "phase5_headline.csv",
        "sensitivity": "phase5_sensitivity_curve.csv",
        "model_a": "phase4_model_a_coefficients.csv",
        "model_scores": "phase4_model_scores.csv",
        "base_load": "phase5_base_load.csv",
        "published": "phase5_published_comparison.csv",
        "detectors": "phase6_pooled_answer.csv",
        "quality": "phase1_data_quality.csv",
        "decomposition": "phase8_waste_decomposition.csv",
        "temp_response": "phase8_temperature_response.csv",
        "forecast_scores": "phase9_forecast_scores.csv",
        "forecast_baselines": "phase9_baselines.csv",
        "forecast_daily": "phase9_forecast_daily.csv",
        "forecast_importance": "phase9_feature_importance.csv",
        "forecast_coverage": "phase9_coverage.csv",
    }
    out = {}
    for key, filename in wanted.items():
        path = C.RESULTS_DIR / filename
        if path.is_file():
            out[key] = pd.read_csv(path)
    return out


# On a local clone the parquet is already here and this is a no-op. On a fresh
# deploy there is no data/ directory at all, so the first boot fetches it.
if not bootstrap.data_is_present():
    with st.spinner("First run on this machine -- fetching the saved tables..."):
        bootstrap.ensure_data()

available = D.available_buildings()
if not available:
    st.error(
        "No dashboard data found, and it could not be fetched.\n\n"
        "Either run the notebooks and export:\n\n"
        "```\npython -c \"import sys; sys.path.insert(0, '.'); "
        "from src import dashboard; dashboard.export_all()\"\n```\n\n"
        "or pull the saved copy:\n\n"
        "```\npython tools/get_cache.py --dashboard\n```"
    )
    st.stop()

results = load_results()
st.html(Path(__file__).with_name("style.css"))
st.html(
    '<header class="sg-brand"><span class="sg-mark" aria-hidden="true"><i></i><i></i><i></i></span>'
    'SMARTGRID-X <small>IIIT Delhi · Campus energy</small></header>'
)

# ---------------------------------------------------------------------------
# Controls
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("Dashboard controls")
    building = st.selectbox(
        "Building", available, format_func=lambda b: b.replace("_", " ")
    )

    data = load_building(building)
    first_day = data.index.min().date()
    last_day = data.index.max().date()

    # Default to the first fortnight of the held-out test period rather than to
    # the final fortnight of the record. Both are test data, but consumption on
    # this campus rose steadily and the models were fitted on 2014-2016, so the
    # very end of the record is the most drifted stretch there is -- opening on
    # it would show a wall of anomaly flags that says more about the model's age
    # than about the building. The drift is surfaced explicitly below instead.
    test_days = data.index[data["split"] == "test"]
    anchor = test_days.min().date() if len(test_days) else first_day
    default_start = max(first_day, anchor)
    default_end = min(last_day, default_start + pd.Timedelta(days=14))

    date_range = st.date_input(
        "Date range",
        value=(default_start, default_end),
        min_value=first_day,
        max_value=last_day,
    )

    st.caption(f"Available {first_day:%d %b %Y} – {last_day:%d %b %Y}")
    st.divider()
    st.markdown("**Chart layers**")
    show_expected = st.checkbox("Show expected power", value=True)
    show_low_occ = st.checkbox("Shade low-occupancy periods", value=True)
    has_weather = "temp_c" in data.columns and data["temp_c"].notna().any()
    show_weather = st.checkbox(
        "Show outdoor temperature", value=True, disabled=not has_weather,
        help="Delhi airport METAR. The airport is about 25 km from campus, so "
             "this is a proxy for campus weather rather than a measurement of it.",
    ) if has_weather else False

start = end = None
window = data.iloc[:0]
if date_range:
    start, end = date_range[0], date_range[-1]
    tz = data.index.tz
    lower = pd.Timestamp(start).tz_localize(tz)
    upper = (pd.Timestamp(end) + pd.Timedelta(days=1)).tz_localize(tz)
    window = data.loc[(data.index >= lower) & (data.index < upper)]

# ---------------------------------------------------------------------------
# Key numbers
# ---------------------------------------------------------------------------
headline = results.get("headline", pd.DataFrame())
name = building.replace("_", " ")
row = headline.loc[headline["building"] == building] if not headline.empty else headline
decomposition = results.get("decomposition")

st.html(
    f'<div class="sg-heading"><h1>{name}</h1>'
    f'<p>I-BLEND campus study · {first_day:%b %Y} – {last_day:%b %Y}</p></div>'
)
overview, lab, reference, comparisons, methods, waste_forecast = st.tabs(
    ["Overview", "Machine Learning Lab", "Formulas", "Building comparisons", "Methods & data quality", "Waste forecast"]
)

with overview:
    if not row.empty:
        entry = row.iloc[0]
        ratio = entry["intensity ratio"]
        if pd.isna(ratio):
            finding = (
                '<strong class="sg-empty">No qualifying intervals</strong>'
                f'No occupancy reading meets the threshold of {entry["threshold"]:.1f} devices.'
            )
        else:
            finding = (
                f'At low occupancy, {name} still draws <strong>{ratio:.0%}</strong>'
                'of its average power.'
            )

        profile = ""
        hourly = results.get("hourly")
        if hourly is not None and building in hourly:
            values = hourly.sort_values("hour")[building]
            peak = values.max()
            if peak > 0:
                bars = "".join(
                    f'<i style="height:{100 * value / peak:.1f}%"></i>'
                    for value in values.fillna(0)
                )
                profile = (
                    f'<figure><figcaption>Mean power by hour · peak {peak / 1000:.1f} kW</figcaption>'
                    f'<div class="sg-bars" aria-hidden="true">{bars}</div>'
                    '<div class="sg-hours"><span>00h</span><span>12h</span><span>23h</span></div></figure>'
                )
        st.html(f'<section class="sg-hero"><p>{finding}</p>{profile}</section>')
        if building == "Lecture":
            st.html(f'<p class="sg-note">Only {entry["coverage %"]:.1f}% of Lecture’s record is usable. '
                    'This estimate covers intervals with working meters and occupancy data.</p>')

        st.caption("Full-period results")
        with st.container(key="record_metrics"):
            share_card, base_card, occupant_card, cooling_card = st.columns(4)
        share_card.metric(
            "Low-occupancy energy share", "N/A" if pd.isna(ratio) else f"{entry['low-occupancy energy share %']:.1f}%",
            help=f"Share of energy used at or below {entry['threshold']:.1f} devices.",
        )
        base_card.metric("Estimated base load", f"{entry['base load a (kW)']:.1f} kW",
                         help="Power model estimate at zero observed devices.")
        occupant_card.metric("Per extra device", f"{entry['watts per occupant b']:.0f} W",
                             help="Estimated change in power per additional WiFi-associated device.")
        # Phase 8: of the power drawn while nearly empty, how much is cooling?
        cooling_label, cooling_help = "n/a", "Phase 8 decomposition not available."
        if decomposition is not None:
            match = decomposition[decomposition["building"] == building]
            if not match.empty:
                found = match.iloc[0]
                if bool(found["identifiable"]):
                    cooling_label = f"{found['weather_share_pct']:.1f}%"
                    cooling_help = (
                        "Of the power drawn while nearly empty, the share explained "
                        f"by outdoor temperature. Cooling starts around "
                        f"{found['base_c']:.0f} C in this building. The rest is "
                        "drawn regardless of the weather."
                    )
                else:
                    cooling_label = "N/A"
                    cooling_help = str(found["reason"])
        cooling_card.metric("Cooling share at low occupancy", cooling_label, help=cooling_help)

    else:
        st.info("Full-period estimates are unavailable for this building.")

    campus.render(headline, building)

    st.subheader("Power and occupancy")
    if date_range:
        st.caption(f"Selected window · {start:%d %b %Y} – {end:%d %b %Y}")
    if not date_range:
        st.info("Select a date to view the building timeline.")
    elif window.empty:
        st.info("No data in the selected range.")
    else:
        base_c = None
        if decomposition is not None:
            match = decomposition[decomposition["building"] == building]
            if not match.empty and pd.notna(match.iloc[0]["base_c"]):
                base_c = float(match.iloc[0]["base_c"])

        chart, stride = charts.timeline(
            window,
            show_expected=show_expected,
            show_low_occ=show_low_occ,
            show_weather=show_weather,
            threshold=row.iloc[0]["threshold"] if not row.empty else None,
            base_c=base_c,
        )
        with st.container(key="timeline_plot"):
            st.altair_chart(chart, width="stretch")

        chart_notes = [
            "Drag to pan, scroll to zoom, hover for the readings — all three "
            "panels move together.",
            "Occupancy counts WiFi-associated devices. Its dashed line marks the "
            "low-occupancy threshold.",
        ]
        if show_low_occ:
            chart_notes.append("Shading marks low-occupancy intervals.")
        if show_weather:
            chart_notes.append("Temperature comes from Delhi airport, about 25 km from campus.")
        if stride > 1:
            chart_notes.append(
                f"The lines show every {stride}th reading so a long window stays "
                "responsive; anomaly markers are drawn in full."
            )
        st.caption(" ".join(chart_notes))

        window_rate = 100 * float(window["band"].eq("ANOMALY").mean())
        overall_rate = 100 * float(data["band"].eq("ANOMALY").mean())

        with st.container(key="window_metrics"):
            summary = st.columns(4)
        summary[0].metric("Intervals shown", f"{len(window):,}")
        summary[1].metric(
            "Anomaly flags",
            f"{int(window['band'].eq('ANOMALY').sum()):,}",
            delta=f"{window_rate:.1f}% vs {overall_rate:.1f}% overall",
            delta_color="off",
            help="Share of intervals flagged in this window, against the share "
                 "across this building's whole record.",
        )
        summary[2].metric("Low-occupancy intervals",
                          f"{int(window['low_occupancy'].sum()):,}")
        if show_weather and window["temp_c"].notna().any():
            summary[3].metric(
                "Temperature in window",
                f"{window['temp_c'].mean():.0f} °C avg",
                delta=f"{window['temp_c'].min():.0f} to {window['temp_c'].max():.0f} C",
                delta_color="off",
            )
        else:
            summary[3].metric("Energy in window",
                              f"{window['power_w'].sum() / 1000 * (10 / 60):,.0f} kWh")

        # If this window is flagging far more than the building normally does, say
        # why rather than letting the reader assume the building is on fire.
        if overall_rate > 0 and window_rate > max(3 * overall_rate, 5.0):
            st.warning(
                f"**This window flags {window_rate:.0f}% of intervals against "
                f"{overall_rate:.1f}% across the whole record — that is the model "
                "ageing, not a fault.** These models are fitted on 2014–2016, and "
                "campus consumption grew 32–48% over the record. From around August "
                "2017 the Academic building also began drawing power in the small "
                "hours, and a fixed historical baseline re-reports that same change "
                "every day. Section 9 of the report covers it; a deployed detector "
                "would need periodic refitting.",
                icon="📈",
            )

with lab:
    ml_lab.render(building, data, window, start, end, results)

with reference:
    formulas.render(building, results)

with comparisons:
    st.subheader("Low-occupancy threshold sensitivity")

    sensitivity = results.get("sensitivity")
    if sensitivity is not None:
        with st.container(key="threshold_plot"):
            st.altair_chart(
                charts.sensitivity(sensitivity, building, C.LOW_OCC_FRACTION),
                width="stretch",
            )
        st.caption(
            "The headline uses 5%. This curve shows what every other threshold from "
            "0% to 20% would have given, so the finding can be judged independently "
            "of that choice. The selected building is picked out; the rest stay in "
            "grey because the point is that the ranking does not move. Hover any "
            "line to read it, drag to pan, scroll to zoom."
        )

    with st.expander("Full-period results by building"):
        if not headline.empty:
            st.dataframe(headline, width="stretch", hide_index=True)

    with st.expander("Weather and cooling estimates", expanded=True):
        if decomposition is not None:
            st.dataframe(decomposition, width="stretch", hide_index=True)
            st.caption(
                "Within low-occupancy intervals, power is fitted against cooling "
                "degree hours with hour-of-day controlled for. The intercept is "
                "drawn regardless of weather (a controls problem); the slope times "
                "the degree hours is cooling an empty building (a setpoint "
                "problem). Where the fitted slope comes out negative the building "
                "is shut during the hot months, so season and usage are confounded "
                "and no split is reported."
            )
        response = results.get("temp_response")
        if response is not None:
            st.dataframe(response, width="stretch", hide_index=True)
            st.caption(
                "Mean power by outdoor temperature band. Cooled buildings climb; "
                "the Lecture building falls, which is the negative control working."
            )

with methods:
    st.subheader("Methods & data quality")
    with st.expander("Data coverage by building", expanded=True):
        quality = results.get("quality")
        if quality is not None:
            st.dataframe(quality, width="stretch", hide_index=True)

    with st.expander("Does occupancy help an anomaly detector?"):
        detectors = results.get("detectors")
        if detectors is not None:
            st.dataframe(detectors, width="stretch", hide_index=True)
            st.caption(
                "Detector T uses time only; Detector O adds occupancy. All five fair "
                "comparisons favour O, by one to three percentage points each, with "
                "the largest gains on the waste anomalies. The anomalies used to "
                "score them were SYNTHETIC, injected with a fixed seed purely to "
                "create known labels."
            )

    with st.expander("Comparison with published figures"):
        published = results.get("published")
        if published is not None:
            st.dataframe(published, width="stretch", hide_index=True)
            st.caption(
                "Applying Masoso & Grobler's clock-based definition to this data "
                "gives 55.2% for the Academic building and 55.0% for the Library, "
                "against their published 56%."
            )

with waste_forecast:
    forecast_page.render(building, data, results)

st.divider()
st.caption(
    "Data: I-BLEND (Rashid, Singh & Singh, Scientific Data 2019). "
    "Occupancy is a count of WiFi-associated devices, not people, and never "
    "reaches zero — which is why every result here uses a relative "
    "low-occupancy threshold rather than 'empty'. Full method and caveats in "
    "docs/PROJECT_REPORT.md."
)
