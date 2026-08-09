"""Historical daily max/min temperature for London.

Two providers, both free and key-less:

``open-meteo``
    ERA5 reanalysis via the Open-Meteo archive API. 1940 -> two days ago,
    gap-free, works for any lat/lon. Smoother than a real thermometer (it is a
    ~9-25 km grid cell), but complete and current.

``ncei``
    Genuine station observations from GHCN-Daily via NOAA's Access Data
    Service. Real instrument readings, but with gaps and a few months of lag.

Both return the same shape: a DataFrame indexed by date with ``tmax``/``tmin``
columns in degrees Celsius.

Responses are cached under ``data/cache`` so repeated plotting works offline.
"""

from dataclasses import dataclass
from io import StringIO
from pathlib import Path

import pandas as pd
import requests

CACHE_DIR = Path("data/cache")

OPEN_METEO_URL = "https://archive-api.open-meteo.com/v1/archive"
NCEI_URL = "https://www.ncei.noaa.gov/access/services/data/v1"

# Open-Meteo's archive lags real time by ~2 days; NCEI station data by months.
STALENESS_TOLERANCE = {"open-meteo": 5, "ncei": 120}


@dataclass(frozen=True)
class Location:
    """A place to pull weather for, and its nearest GHCN-Daily station."""

    name: str
    latitude: float
    longitude: float
    station: str  # GHCN-Daily station id, used by the `ncei` source


# UKE00107650 is Heathrow's ECA&D-blended GHCN record (1959-12-31 onwards).
# Note: NOT UK000056225 -- despite what you may find in older scripts, that id
# is Oxford, ~90 km northwest of London.
HEATHROW = Location("London Heathrow", 51.4780, -0.4610, "UKE00107650")


def load_daily(
    location: Location = HEATHROW,
    source: str = "open-meteo",
    start: str = "1950-01-01",
    end: str | None = None,
    refresh: bool = False,
) -> pd.DataFrame:
    """Return daily ``tmax``/``tmin`` in °C, indexed by date.

    Downloads on first call and caches to disk; later calls re-download only if
    the cache does not reach close enough to ``end``, or if ``refresh`` is set.
    """
    if source not in ("open-meteo", "ncei"):
        raise ValueError(f"unknown source {source!r}; use 'open-meteo' or 'ncei'")

    end_ts = pd.Timestamp(end) if end else pd.Timestamp.today().normalize()
    start_ts = pd.Timestamp(start)

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    tag = location.station if source == "ncei" else f"{location.latitude}_{location.longitude}"
    cache_path = CACHE_DIR / f"{source}_{tag}_{start_ts.date()}.csv"

    if not refresh and cache_path.exists():
        cached = pd.read_csv(cache_path, index_col=0, parse_dates=True)
        stale_by = (end_ts - cached.index.max()).days
        if stale_by <= STALENESS_TOLERANCE[source]:
            return cached

    if source == "open-meteo":
        df = _fetch_open_meteo(location, start_ts, end_ts)
    else:
        df = _fetch_ncei(location, start_ts, end_ts)

    df.to_csv(cache_path)
    print(f"Cached {len(df):,} days ({df.index.min().date()} -> {df.index.max().date()}) to {cache_path}")
    return df


def _fetch_open_meteo(location: Location, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    print(f"Fetching ERA5 for {location.name} from Open-Meteo ...")
    response = requests.get(
        OPEN_METEO_URL,
        params={
            "latitude": location.latitude,
            "longitude": location.longitude,
            "start_date": str(start.date()),
            "end_date": str(end.date()),
            "daily": "temperature_2m_max,temperature_2m_min",
            "timezone": "Europe/London",
        },
        timeout=120,
    )
    response.raise_for_status()
    daily = response.json()["daily"]

    return (
        pd.DataFrame(
            {
                "date": pd.to_datetime(daily["time"]),
                "tmax": daily["temperature_2m_max"],
                "tmin": daily["temperature_2m_min"],
            }
        )
        .set_index("date")
        .dropna(how="all")
    )


def _fetch_ncei(location: Location, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    print(f"Fetching GHCN-Daily station {location.station} from NOAA NCEI ...")
    response = requests.get(
        NCEI_URL,
        params={
            "dataset": "daily-summaries",
            "stations": location.station,
            "startDate": str(start.date()),
            "endDate": str(end.date()),
            "dataTypes": "TMAX,TMIN",
            "format": "csv",
            "units": "metric",
        },
        timeout=120,
    )
    response.raise_for_status()

    return (
        pd.read_csv(StringIO(response.text), parse_dates=["DATE"])
        .rename(columns={"DATE": "date", "TMAX": "tmax", "TMIN": "tmin"})
        .set_index("date")[["tmax", "tmin"]]
        .sort_index()
        .dropna(how="all")
    )
