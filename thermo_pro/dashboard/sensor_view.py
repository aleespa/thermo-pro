"""Indoor sensor page: the ThermoPro record, and how it tracks outdoors."""

import pandas as pd
import streamlit as st

from thermo_pro import figures
from thermo_pro import plotly_figures as pf
from thermo_pro.data import HUMIDITY, TEMP
from thermo_pro.dashboard import loaders
from thermo_pro.dashboard.render import plotly_block

COLUMN_LABELS = {TEMP: "Temperature", HUMIDITY: "Humidity"}


def _controls() -> dict:
    st.sidebar.header("Indoor sensor")
    column = st.sidebar.radio(
        "Measure", list(COLUMN_LABELS), format_func=COLUMN_LABELS.get, horizontal=True
    )

    first, last = loaders.sensor_date_range()
    span = st.sidebar.date_input(
        "Date range", value=(first.date(), last.date()),
        min_value=first.date(), max_value=last.date(),
        help="The log has a gap between March and July 2025 — the device buffer holds "
             "about 20 days, so anything not synced in time was overwritten.",
    )
    source = st.sidebar.selectbox(
        "Outdoor source", ("open-meteo", "ncei"),
        help="Used by the indoor-vs-outdoor comparison.",
    )
    return {"column": column, "span": span, "source": source}


def _span_bounds(span, first, last) -> tuple[pd.Timestamp, pd.Timestamp]:
    """A half-finished range picker yields a single date; fall back to the full record."""
    if not isinstance(span, (tuple, list)) or len(span) != 2:
        return first, last
    return pd.Timestamp(span[0]), pd.Timestamp(span[1])


def render() -> None:
    st.title("Indoor sensor")
    opts = _controls()
    column, source = opts["column"], opts["source"]

    first, last = loaders.sensor_date_range()
    start, end = _span_bounds(opts["span"], first, last)
    df = loaders.sensor().loc[start : end + pd.Timedelta(days=1)]
    if df.empty:
        st.warning("No readings in that date range.")
        return

    label = COLUMN_LABELS[column].lower()
    window = (start.date(), end.date())
    st.caption(
        f"{len(df):,} readings, {df.index.min():%d %b %Y} to {df.index.max():%d %b %Y}."
    )
    st.divider()

    _over_time(df, column, label, window)
    _diurnal(df, column, label, window)

    # No widget of its own, so no fragment.
    st.subheader("Against London outdoors")
    plotly_block(
        lambda: pf.plot_indoor_vs_outdoor(df, loaders.outdoor(source)),
        key=("indoor_outdoor", source, window),
        filename="sensor_indoor_vs_outdoor.png",
        png_build=lambda: figures.plot_indoor_vs_outdoor(df, loaders.outdoor(source)),
    )

    _density(df, window)


@st.fragment
def _over_time(df, column, label, window) -> None:
    st.subheader(f"Indoor {label} over the record")
    smooth = st.slider("Smoothing (days)", 1, 30, value=7, key="sensor_smooth")
    plotly_block(
        lambda: pf.plot_daily_range(df, column, smooth=smooth),
        key=("daily_range", column, window, smooth),
        filename=f"sensor_daily_{label}.png",
        png_build=lambda: figures.plot_daily_range(df, column, smooth=smooth),
    )


@st.fragment
def _diurnal(df, column, label, window) -> None:
    st.subheader("The shape of an average day")
    min_days = st.slider(
        "Minimum days behind each hour", 1, 30, value=5, key="diurnal_min_days",
        help="Month-hours backed by fewer days than this are dropped. The log has gaps, "
             "and a month present for one morning would otherwise draw a stub curve.",
    )
    plotly_block(
        lambda: pf.plot_diurnal_profiles(df, column, min_days=min_days),
        key=("diurnal", column, window, min_days),
        filename=f"sensor_diurnal_{label}.png",
        png_build=lambda: figures.plot_diurnal_profiles(df, column, min_days=min_days),
    )


@st.fragment
def _density(df, window) -> None:
    st.subheader("Temperature against humidity")
    gridsize = st.slider("Bin resolution", 15, 80, value=42, key="density_gridsize")
    plotly_block(
        lambda: pf.plot_joint_density(df, gridsize=gridsize),
        key=("density", window, gridsize),
        filename="sensor_joint_density.png",
        png_build=lambda: figures.plot_joint_density(df, gridsize=gridsize),
    )
