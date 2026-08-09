"""London climate page: how unusual was a given year?"""

import streamlit as st

from thermo_pro import climate, climate_figures
from thermo_pro import plotly_climate_figures as pcf
from thermo_pro.dashboard import loaders
from thermo_pro.dashboard.render import plotly_block

COLUMN_LABELS = {"tmax": "Daily maximum", "tmin": "Daily minimum"}
SOURCE_HELP = (
    "**open-meteo** — ERA5 reanalysis: gap-free and current to two days ago, but a "
    "~9–25 km grid cell rather than a thermometer.\n\n"
    "**ncei** — real GHCN-Daily observations at Heathrow: genuine readings, with "
    "gaps and a few months of lag."
)


def _controls() -> dict:
    st.sidebar.header("London climate")
    source = st.sidebar.selectbox("Data source", ("open-meteo", "ncei"), help=SOURCE_HELP)

    first, last = loaders.outdoor_year_range(source)
    # Most recent first: the interesting years are at the recent end, and a
    # dropdown makes picking a specific year direct rather than a drag.
    years = list(range(last, first, -1))
    default = min(2022, last)
    year = st.sidebar.selectbox(
        "Year", years, index=years.index(default) if default in years else 0
    )
    baseline = st.sidebar.slider(
        "Baseline length (years)", 5, 40, value=30,
        help="The complete years immediately before the selected one, clipped to what "
             "the record holds. A year is never scored against a baseline containing itself.",
    )
    column = st.sidebar.radio(
        "Measure", list(COLUMN_LABELS), format_func=COLUMN_LABELS.get, horizontal=True
    )
    return {"source": source, "year": year, "baseline": baseline, "column": column}


def _tiles(stats: dict) -> None:
    lo, hi = stats["baseline"]
    a, b, c, d = st.columns(4)
    a.metric("Mean", f"{stats['year_mean']:.2f} °C", f"{stats['anomaly']:+.2f} °C",
             delta_color="off", border=True,
             help=f"Baseline mean {stats['baseline_mean']:.2f} °C")
    b.metric("Standard deviations", f"{stats['z_score']:+.2f} σ", border=True,
             help="Distance from the baseline spread of annual means")
    c.metric("Warmer than", f"{stats['percentile_rank']:.0f}%", border=True,
             help=f"of the {stats['baseline_n_years']} baseline years")
    d.metric("Days past the extremes",
             f"{stats['days_above_p90']} hot / {stats['days_below_p10']} cold", border=True,
             help="Above the 90th or below the 10th percentile for that calendar day")

    st.caption(
        f"{stats['year']} {COLUMN_LABELS[stats['column']].lower()} temperature against a "
        f"{lo}–{hi} baseline ({stats['baseline_n_years']} years, "
        f"{stats['days_observed']} days observed)."
    )
    if stats["partial"]:
        st.info(
            f"{stats['year']} is incomplete. Every baseline year is cut to the same "
            f"{stats['days_observed']} calendar days so the comparison stays like-for-like — "
            "otherwise a year ending mid-summer would look far warmer than it is.",
            icon="✂️",
        )


def render() -> None:
    st.title("London climate")
    opts = _controls()
    source, year, column = opts["source"], opts["year"], opts["column"]

    df = loaders.outdoor(source)
    period = climate.baseline_years(df, year, length=opts["baseline"])
    grid = loaders.year_grid(source, column)
    clim = loaders.climatology(source, column, period)

    _tiles(loaders.summarise(source, year, period, column))
    st.divider()

    # No fragment on this one: it owns no widget, so nothing could ever rerun it
    # in isolation, and a widget elsewhere reruns the whole page regardless.
    st.subheader("Where the year sits in the whole record")
    plotly_block(
        lambda: pcf.plot_year_ranking(df, year, period, column),
        key=("ranking", source, year, period, column),
        filename=f"{year}_{column}_ranking.png",
        png_build=lambda: climate_figures.plot_year_ranking(df, year, period, column),
    )

    _cumulative(df, source, year, period, column, clim, grid)

    st.subheader("Which months were unusual")
    plotly_block(
        lambda: pcf.plot_monthly_anomaly(df, year, period, column, clim=clim),
        key=("monthly", source, year, period, column),
        filename=f"{year}_{column}_monthly.png",
        png_build=lambda: climate_figures.plot_monthly_anomaly(df, year, period, column, clim=clim),
    )

    _daily(df, source, year, period)

    with st.expander("Summary as text"):
        st.code(climate.format_summary(loaders.summarise(source, year, period, column)))


@st.fragment
def _cumulative(df, source, year, period, column, clim, grid) -> None:
    """Owns `highlight_recent`, so that slider reruns only this block."""
    st.subheader("How the departure accumulated")
    recent = st.slider("Recent years to highlight in blue", 0, 15, value=5,
                       key="highlight_recent")
    plotly_block(
        lambda: pcf.plot_cumulative_anomaly(
            df, year, period, column, highlight_recent=recent, clim=clim, grid=grid
        ),
        key=("cumulative", source, year, period, column, recent),
        filename=f"{year}_{column}_cumulative.png",
        png_build=lambda: climate_figures.plot_cumulative_anomaly(
            df, year, period, column, highlight_recent=recent, clim=clim, grid=grid
        ),
    )


@st.fragment
def _daily(df, source, year, period) -> None:
    """Owns `smooth`. Always draws both measures, so it needs both climatologies."""
    st.subheader("Day by day against the normal envelope")
    smooth = st.slider("Smoothing (days)", 1, 21, value=7, key="daily_smooth")
    clims = {c: loaders.climatology(source, c, period) for c in ("tmax", "tmin")}
    plotly_block(
        lambda: pcf.plot_year_vs_normal(df, year, period, smooth=smooth, clims=clims),
        key=("daily", source, year, period, smooth),
        filename=f"{year}_daily.png",
        png_build=lambda: climate_figures.plot_year_vs_normal(
            df, year, period, smooth=smooth, clims=clims
        ),
    )
