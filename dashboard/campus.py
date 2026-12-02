"""Interactive schematic of the metered campus buildings."""

import json
from pathlib import Path

import streamlit as st


def render(headline, building):
    st.subheader("Campus energy map")
    st.caption("IIIT Delhi · Schematic layout · Full study period. Hover, tap, or focus a building to inspect its readings.")
    if headline.empty:
        st.info("The campus map needs the published building results.")
        return

    columns = {
        "building": "id",
        "mean power overall (kW)": "average",
        "mean power when low (kW)": "low",
        "total kWh measured": "energy",
        "coverage %": "coverage",
    }
    rows = headline[list(columns)].rename(columns=columns)
    # JSON null carries unavailable results, including Facilities' low-occupancy mean.
    payload = {"selected": building, "buildings": json.loads(rows.to_json(orient="records"))}
    html = Path(__file__).with_name("campus.html").read_text(encoding="utf-8")
    html = html.replace("__CAMPUS_DATA__", json.dumps(payload, allow_nan=False).replace("<", "\\u003c"))
    if hasattr(st, "iframe"):
        st.iframe(html, tab_index=0)
    else:
        from streamlit.components.v1 import html as embed
        embed(html, height=650, scrolling=True, tab_index=0)
