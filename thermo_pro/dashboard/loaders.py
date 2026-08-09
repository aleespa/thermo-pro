"""Cached data and compute for the dashboard.

Streamlit re-runs the whole script on every widget change, so anything slow has
to be memoised. Measured costs on this dataset:

    read_multiple_files   2.9 s     <- dominates everything
    year_grid             0.014 s
    climatology           0.027 s
    figure render         0.08-0.46 s

Cached functions take **scalar** arguments only and call the cached loaders
internally. Passing a DataFrame as an argument would make Streamlit hash the
whole frame on every call, which for the 575k-row sensor record costs more than
the work being cached.
"""

import pandas as pd
import streamlit as st

from thermo_pro import climate
from thermo_pro.climate_sources import HEATHROW, load_daily
from thermo_pro.data import HUMIDITY, TEMP, read_multiple_files
from thermo_pro.paths import SENSOR_FILES


@st.cache_data(show_spinner="Loading the London daily record…")
def outdoor(source: str) -> pd.DataFrame:
    """Daily tmax/tmin for Heathrow. Disk-cached underneath; this avoids the re-parse."""
    return load_daily(location=HEATHROW, source=source)


@st.cache_data(show_spinner="Reading the ThermoPro logs…", max_entries=1)
def sensor() -> pd.DataFrame:
    """The full indoor record, ~575k rows.

    The raw ``Date``/``Time`` string columns are most of the frame's memory and
    are never read again once ``Datetime`` is the index, so they are dropped
    here. That keeps the cached copy small enough that ``cache_data`` -- which
    hands back an independent copy, and so cannot be corrupted by a caller --
    stays cheaper than sharing one mutable frame via ``cache_resource``.
    """
    return read_multiple_files(SENSOR_FILES)[[TEMP, HUMIDITY]]


@st.cache_data
def year_grid(source: str, column: str) -> pd.DataFrame:
    """Years x 365 matrix. Independent of the baseline, so it survives that slider."""
    return climate.year_grid(outdoor(source), column)


@st.cache_data
def climatology(source: str, column: str, period: tuple[int, int]) -> pd.DataFrame:
    return climate.climatology(
        outdoor(source), column, period, grid=year_grid(source, column)
    )


@st.cache_data
def summarise(source: str, year: int, period: tuple[int, int], column: str) -> dict:
    return climate.summarise(outdoor(source), year, period, column=column)


@st.cache_data
def outdoor_year_range(source: str) -> tuple[int, int]:
    index = outdoor(source).index
    return int(index.year.min()), int(index.year.max())


@st.cache_data
def sensor_date_range() -> tuple[pd.Timestamp, pd.Timestamp]:
    index = sensor().index
    return index.min().normalize(), index.max().normalize()
