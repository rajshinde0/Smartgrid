"""Formula reference for the dashboard and its ML experiments."""

import pandas as pd
import streamlit as st

from src import config as C


def render(building, results):
    name = building.replace("_", " ")
    st.subheader("Formula reference")
    st.caption("Each observation is a 10-minute interval. Occupancy is measured in connected WiFi devices.")

    with st.expander("Power prediction · linear regression and random forest", expanded=True):
        st.markdown("**Linear regression**")
        st.latex(r"\widehat P(x)=a+\frac{b}{1000}\,x")
        st.write("For x devices, the predicted power is the base load a (kW) plus b watts per device, converted to kW.")
        coefficients = results.get("model_a")
        if coefficients is not None:
            rows = coefficients.loc[coefficients["building"] == building]
            if not rows.empty:
                base = rows.iloc[0]["a: base load (kW)"]
                slope = rows.iloc[0]["b: watts per occupant"] / 1000
                st.caption(f"{name} at 10 devices · {base:.2f} kW + 10 × {slope:.4f} kW/device "
                           f"≈ {base + 10 * slope:.2f} kW")
        st.markdown("**Random forest**")
        st.latex(r"\widehat P(x)=\frac{1}{B}\sum_{j=1}^{B} f_j(x)")
        st.write("Each tree gives a power estimate for the same device count. The live forest averages B = 50 tree estimates.")

    with st.expander("Model evaluation · MAE, RMSE and R²"):
        st.write("Across n test readings, Pᵢ is measured power in kW, P̂ᵢ is predicted power, "
                 "and P̄ is the mean measured power in the test period.")
        st.markdown("**Mean absolute error** · average size of a prediction error, in kW.")
        st.latex(r"\mathrm{MAE}=\frac{1}{n}\sum_i |P_i-\widehat P_i|")
        st.markdown("**Root mean squared error** · gives larger errors more weight, also in kW.")
        st.latex(r"\mathrm{RMSE}=\sqrt{\frac{1}{n}\sum_i (P_i-\widehat P_i)^2}")
        st.markdown("**R²** · a negative score means predicting the test mean would have produced a smaller squared error.")
        st.latex(r"R^2=1-\frac{\sum_i(P_i-\widehat P_i)^2}{\sum_i(P_i-\bar P)^2}")

    with st.expander("Energy and occupancy · threshold, share and intensity"):
        st.markdown("**Energy per 10-minute interval** · multiply mean power in kW by one sixth of an hour.")
        st.latex(r"E_i\;(\mathrm{kWh})=P_i\;(\mathrm{kW})\times\frac{10}{60}\;\mathrm{h}")
        st.markdown("**Low-occupancy threshold** · an interval qualifies when its device count is at or below τ.")
        st.latex(rf"\tau={C.LOW_OCC_FRACTION:g}\times Q_{{{C.LOW_OCC_PERCENTILE}}}(x)")
        st.caption(f"Q denotes the {C.LOW_OCC_PERCENTILE}th percentile of usable device counts in this building.")
        st.markdown("**Low-occupancy energy share** · percentage of all measured energy consumed during qualifying intervals.")
        st.latex(r"S=100\,\frac{\sum_{i:\,x_i\le\tau}E_i}{\sum_i E_i}")
        st.markdown("**Power intensity at low occupancy** · the overview headline, shown as a percentage.")
        st.latex(r"I=100\,\frac{\bar P_{\mathrm{low}}}{\bar P_{\mathrm{all}}}")
        headline = results.get("headline")
        if headline is not None:
            rows = headline.loc[headline["building"] == building]
            if not rows.empty:
                row = rows.iloc[0]
                ratio = row["intensity ratio"]
                if pd.isna(ratio):
                    st.caption(f"{name} has no qualifying intervals at {row['threshold']:g} devices. "
                               "Its mean low-occupancy power and intensity are undefined.")
                else:
                    st.caption(f"{name} · {row['mean power when low (kW)']:.2f} kW at low occupancy ÷ "
                               f"{row['mean power overall (kW)']:.2f} kW overall ≈ {ratio:.0%}.")

    with st.expander("Anomaly flags · expected power, excess and score"):
        st.markdown("**Expected power** · the timeline adjusts the model estimate f by its mean validation error.")
        st.latex(r"\widehat P_i=f(X_i)+\overline{(P-f(X))}_{\mathrm{validation}}")
        st.markdown("**Excess power** · subtract the time-plus-occupancy estimate from the meter reading.")
        st.latex(r"r_i=P_i-\widehat P_i")
        st.markdown("**Robust anomaly score** · center each residual on the median test residual m. "
                    "MAD is the median absolute deviation of the test residuals from m.")
        st.latex(r"z_i=\frac{r_i-m}{1.4826\,\mathrm{MAD}}")
        st.caption(f"The saved scores use watts and substitute a scale of 1 W if MAD is zero. "
                   f"The dashboard labels {C.Z_WARNING:g} ≤ z < {C.Z_ANOMALY:g} as a warning "
                   f"and z ≥ {C.Z_ANOMALY:g} as an anomaly.")
        st.markdown("**Flag rate** · percentage of readings marked as anomalies in the selected window.")
        st.latex(r"100\,\frac{N_{\mathrm{anomaly}}}{N_{\mathrm{window}}}")

    with st.expander("Weather · cooling degree-hours and cooling share"):
        st.markdown("**Cooling degree-hours** · Tᵢ is outdoor temperature and Tᵦ is the fitted cooling base, both in °C.")
        st.latex(r"D_i=\max(0,T_i-T_b)\times\tfrac16\;\mathrm{h}")
        st.markdown("**Cooling share** · β is the fitted increase in watts per degree-hour after accounting for "
                    "hour of day. Average degree-hours and power over low-occupancy readings with weather data.")
        st.latex(r"S_{\mathrm{cool}}=100\,\frac{\beta\,\bar D}{\bar P_{\mathrm{low,weather}}\;(\mathrm W)}")
        st.caption("The dashboard shows N/A when the data cannot identify a cooling contribution.")
