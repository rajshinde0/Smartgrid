"""Interactive versions of the dashboard's timeline and sensitivity charts.

These replace static matplotlib PNGs with Altair charts you can pan, zoom and
hover. Two rules from the rest of the project carry over unchanged:

**No dual axes.** Watts, people and degrees are three different quantities, so
they get three stacked panels sharing one time axis -- never one axis with two
scales, which would let a reader read a relationship off the crossing points
that is not in the data. Zoom and pan are bound across the panels, so the three
always show the same stretch of time.

**Lines break at gaps.** A missing reading ends the segment rather than being
drawn through, so an outage never looks like a straight line between the
readings on either side of it.
"""

from __future__ import annotations

import altair as alt
import pandas as pd

# A fortnight of 10-minute readings is about 2,000 points. Past this many the
# browser starts to feel it, so the *lines* are thinned -- anomaly markers are
# always drawn at full resolution, because they are the point of the chart and
# there are few of them.
MAX_LINE_POINTS = 2500

INK = "#19392e"
MUTED = "#8a8a84"
GRID = "#dbe2da"


def wall_clock(index: pd.DatetimeIndex) -> pd.Series:
    """Campus wall time relabelled as UTC.

    Vega renders temporal axes in the *browser's* timezone. Stripping the
    Asia/Kolkata offset and re-labelling the same clock reading as UTC means a
    reading taken at 14:00 in Delhi shows as 14:00 wherever the page is opened.
    """
    return index.tz_localize(None).tz_localize("UTC")


def _segments(index: pd.DatetimeIndex, step_minutes: int = 10) -> pd.Series:
    """Group id that increments at every gap, so lines break instead of bridging."""
    gap = index.to_series().diff().gt(pd.Timedelta(minutes=step_minutes))
    return gap.cumsum().to_numpy()


def _thin(frame: pd.DataFrame, limit: int = MAX_LINE_POINTS) -> tuple[pd.DataFrame, int]:
    """Take every nth row so long windows stay responsive. Returns (frame, n)."""
    if len(frame) <= limit:
        return frame, 1
    stride = len(frame) // limit + 1
    return frame.iloc[::stride], stride


def _low_occupancy_bands(window: pd.DataFrame) -> pd.DataFrame:
    """Contiguous low-occupancy runs as start/end pairs, for shading."""
    flag = window["low_occupancy"].fillna(False).to_numpy()
    if not flag.any():
        return pd.DataFrame(columns=["start", "end"])
    runs, start = [], None
    times = wall_clock(window.index)
    for i, on in enumerate(flag):
        if on and start is None:
            start = times[i]
        elif not on and start is not None:
            runs.append((start, times[i]))
            start = None
    if start is not None:
        runs.append((start, times[-1]))
    return pd.DataFrame(runs, columns=["start", "end"])


def timeline(
    window: pd.DataFrame,
    *,
    show_expected: bool = True,
    show_low_occ: bool = True,
    show_weather: bool = True,
    threshold: float | None = None,
    base_c: float | None = None,
    height_power: int = 260,
    height_small: int = 120,
) -> tuple[alt.VConcatChart, int]:
    """Stacked power / occupancy / temperature panels on one shared time axis.

    Returns the chart and the thinning stride, so the caller can say so when
    the lines have been sampled.
    """
    thinned, stride = _thin(window)

    points = pd.DataFrame({
        "Time": wall_clock(thinned.index),
        "Local time": thinned.index.strftime("%d %b %Y · %H:%M"),
        "Measured power (kW)": thinned["power_w"] / 1000,
        "Expected power (kW)": thinned["expected_w"] / 1000,
        "Occupancy (devices)": thinned["occupancy"],
        "Temperature (°C)": thinned.get("temp_c"),
        "segment": _segments(thinned.index),
    })

    # Pan and zoom along time. One selection, shared by every panel, so the
    # three never drift out of alignment.
    zoom = alt.selection_interval(bind="scales", encodings=["x"])

    time_axis = alt.X(
        "Time:T", title=None,
        scale=alt.Scale(type="utc"),
        axis=alt.Axis(labelOverlap=True, labelFlush=True, grid=False),
    )
    tooltip = [
        alt.Tooltip("Local time:N", title="Time (IST)"),
        alt.Tooltip("Measured power (kW):Q", format=".2f"),
        alt.Tooltip("Occupancy (devices):Q", format=".0f"),
    ]
    if show_weather and points["Temperature (°C)"].notna().any():
        tooltip.append(alt.Tooltip("Temperature (°C):Q", format=".1f"))

    # ---- power -----------------------------------------------------------
    layers = []

    if show_low_occ:
        bands = _low_occupancy_bands(window)
        if not bands.empty:
            layers.append(
                alt.Chart(bands).mark_rect(color=MUTED, opacity=0.13).encode(
                    x=alt.X("start:T", scale=alt.Scale(type="utc")), x2="end:T")
            )

    layers.append(
        alt.Chart(points).mark_line(strokeWidth=1.6, color="#204537", clip=True).encode(
            x=time_axis,
            y=alt.Y("Measured power (kW):Q", title="Power (kW)",
                    scale=alt.Scale(zero=False),
                    axis=alt.Axis(gridColor=GRID)),
            detail="segment:N",
            tooltip=tooltip,
        )
    )
    if show_expected:
        layers.append(
            alt.Chart(points).mark_line(
                strokeWidth=1.5, color="#2a78d6", strokeDash=[5, 4], clip=True
            ).encode(x=time_axis, y="Expected power (kW):Q", detail="segment:N",
                     tooltip=tooltip)
        )

    # Anomaly markers at full resolution -- never thinned.
    for band, colour, size in (("WARNING", "#fab219", 45), ("ANOMALY", "#d03b3b", 85)):
        hits = window[window["band"] == band]
        if hits.empty:
            continue
        marks = pd.DataFrame({
            "Time": wall_clock(hits.index),
            "Local time": hits.index.strftime("%d %b %Y · %H:%M"),
            "Measured power (kW)": hits["power_w"] / 1000,
            "Anomaly score": hits["z"],
            "Band": band.title(),
        })
        layers.append(
            alt.Chart(marks).mark_point(
                size=size, color=colour, filled=True, opacity=0.95
            ).encode(
                x=time_axis, y="Measured power (kW):Q",
                tooltip=["Local time:N", "Band:N",
                         alt.Tooltip("Measured power (kW):Q", format=".2f"),
                         alt.Tooltip("Anomaly score:Q", format=".2f")],
            )
        )

    power = alt.layer(*layers).properties(height=height_power).add_params(zoom)

    # ---- occupancy -------------------------------------------------------
    occ_layers = [
        alt.Chart(points).mark_line(strokeWidth=1.3, color="#1baf7a", clip=True).encode(
            x=time_axis,
            y=alt.Y("Occupancy (devices):Q", title="Occupancy",
                    axis=alt.Axis(gridColor=GRID)),
            detail="segment:N", tooltip=tooltip,
        )
    ]
    if threshold is not None and pd.notna(threshold):
        occ_layers.append(
            alt.Chart(pd.DataFrame({"y": [threshold]}))
            .mark_rule(color=MUTED, strokeDash=[4, 4])
            .encode(y="y:Q",
                    tooltip=[alt.Tooltip("y:Q", title="Low-occupancy threshold",
                                         format=".1f")])
        )
    panels = [power, alt.layer(*occ_layers).properties(height=height_small)]

    # ---- temperature -----------------------------------------------------
    if show_weather and points["Temperature (°C)"].notna().any():
        temp_layers = [
            alt.Chart(points).mark_line(strokeWidth=1.3, color="#eb6834", clip=True).encode(
                x=time_axis,
                y=alt.Y("Temperature (°C):Q", title="Outdoor °C",
                        scale=alt.Scale(zero=False), axis=alt.Axis(gridColor=GRID)),
                detail="segment:N", tooltip=tooltip,
            )
        ]
        if base_c is not None and pd.notna(base_c):
            temp_layers.append(
                alt.Chart(pd.DataFrame({"y": [float(base_c)]}))
                .mark_rule(color=MUTED, strokeDash=[4, 4])
                .encode(y="y:Q",
                        tooltip=[alt.Tooltip("y:Q", format=".0f",
                                             title="Cooling starts near")])
            )
        panels.append(alt.layer(*temp_layers).properties(height=height_small))

    # The bottom panel is the only one that needs date labels.
    panels[-1] = panels[-1].encode(
        x=alt.X("Time:T", title="Campus time (IST)", scale=alt.Scale(type="utc"),
                axis=alt.Axis(labelOverlap=True, labelFlush=True, grid=False))
    )

    chart = (
        alt.vconcat(*panels, spacing=6)
        .resolve_scale(x="shared", y="independent", color="independent")
    )
    return chart, stride


def sensitivity(curve: pd.DataFrame, building: str, fraction: float) -> alt.LayerChart:
    """Every threshold from 0% to 20%, with the selected building picked out.

    The other six stay on the chart in grey: the point is that the ranking does
    not move, which cannot be seen from one line alone.
    """
    frame = curve.copy()
    frame["Threshold (% of p95)"] = 100 * frame["fraction_of_p95"]
    frame["Energy share (%)"] = frame["share_pct"]
    frame["Building"] = frame["building"].str.replace("_", " ")
    selected = building.replace("_", " ")
    frame["current"] = frame["Building"].eq(selected)

    axes = dict(
        x=alt.X("Threshold (% of p95):Q",
                title="Threshold as % of the building's 95th-percentile occupancy",
                axis=alt.Axis(gridColor=GRID)),
        y=alt.Y("Energy share (%):Q",
                title="% of energy at or below the threshold",
                axis=alt.Axis(gridColor=GRID)),
    )
    tooltip = [
        "Building:N",
        alt.Tooltip("Threshold (% of p95):Q", format=".1f"),
        alt.Tooltip("Energy share (%):Q", format=".2f"),
    ]

    others = alt.Chart(frame[~frame["current"]]).mark_line(
        strokeWidth=1.1, color="#d8d7d1"
    ).encode(detail="Building:N", tooltip=tooltip, **axes)

    current = alt.Chart(frame[frame["current"]]).mark_line(
        strokeWidth=2.6, color="#204537", point=True
    ).encode(tooltip=tooltip, **axes)

    marker = pd.DataFrame({"x": [100 * fraction]})
    rule = alt.Chart(marker).mark_rule(
        color="#d03b3b", strokeDash=[4, 4], strokeWidth=1.3
    ).encode(x="x:Q", tooltip=[alt.Tooltip("x:Q", title="Threshold used in the report",
                                           format=".0f")])
    label = alt.Chart(marker).mark_text(
        text="threshold used in the report", align="left", dx=6, dy=-6,
        fontSize=10, color="#d03b3b", baseline="top",
    ).encode(x="x:Q")

    return (others + current + rule + label).properties(height=320).interactive()
