"""Turn a daily temperature record into "was this year unusual?" answers.

The core idea is a *climatology*: for each of the 365 calendar days, the
distribution of temperatures seen on that day across a baseline period
(conventionally 30 years). A given year is then read against that spread rather
than against a single flat average.

Percentiles are pooled over a +/-7 day window, so each calendar day draws on
~30 years x 15 days of samples instead of 30. Without that the bands are noisy
enough to read as signal.

February 29 is dropped throughout, so every year is 365 days on a common axis.
"""

import numpy as np
import pandas as pd

# A non-leap reference year gives us a fixed 365-day calendar and a real date
# axis to plot against.
REF_YEAR = 2001
REF_CALENDAR = pd.date_range(f"{REF_YEAR}-01-01", f"{REF_YEAR}-12-31", freq="D")
_DOY365 = {(d.month, d.day): i + 1 for i, d in enumerate(REF_CALENDAR)}

PERCENTILES = (10, 25, 50, 75, 90)


def add_calendar(df: pd.DataFrame) -> pd.DataFrame:
    """Add ``year`` and ``doy`` (1-365) columns, dropping February 29."""
    df = df.copy()
    df["year"] = df.index.year
    df["doy"] = [_DOY365.get((m, d)) for m, d in zip(df.index.month, df.index.day)]
    return df.dropna(subset=["doy"]).astype({"doy": int})


def baseline_years(df: pd.DataFrame, year: int, length: int = 30) -> tuple[int, int]:
    """The ``length`` complete years ending just before ``year``.

    Clipped to what the record actually contains, so asking for 30 years of
    baseline on a short record quietly gives you as many as exist.
    """
    first = int(df.index.year.min())
    # Only years before the one under test, so the year can't flatter its own baseline.
    last = year - 1
    if last < first:
        raise ValueError(f"no data before {year}; record starts {first}")
    return max(first, last - length + 1), last


def year_grid(df: pd.DataFrame, column: str) -> pd.DataFrame:
    """Every year of the record as a row of 365 daily values.

    One :func:`add_calendar` pass for the whole record. Callers that want many
    years should slice this rather than call :func:`year_series` per year --
    that re-walks the entire record each time.
    """
    cal = add_calendar(df)
    return (
        cal.pivot_table(index="year", columns="doy", values=column, aggfunc="mean")
        .reindex(columns=range(1, 366))
    )


def climatology(
    df: pd.DataFrame,
    column: str,
    period: tuple[int, int],
    window: int = 7,
    percentiles: tuple[int, ...] = PERCENTILES,
    grid: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Per-calendar-day distribution of ``column`` over the baseline ``period``.

    Returns a frame indexed by day-of-year 1-365 with a ``mean`` column and one
    column per requested percentile (``p10``, ``p25``, ...).

    Pass ``grid`` (from :func:`year_grid`) to reuse an already-built matrix.
    """
    lo, hi = period
    if grid is None:
        grid = year_grid(df, column)
    years = grid.index
    subset = grid[(years >= lo) & (years <= hi)].to_numpy(dtype=float)

    # Wrap the ends so the window is continuous at New Year.
    padded = np.concatenate([subset[:, -window:], subset, subset[:, :window]], axis=1)

    rows = []
    for day in range(365):
        block = padded[:, day : day + 2 * window + 1].ravel()
        block = block[~np.isnan(block)]
        if block.size == 0:
            rows.append([np.nan] * (len(percentiles) + 1))
            continue
        rows.append([block.mean(), *np.percentile(block, percentiles)])

    return pd.DataFrame(
        rows,
        index=pd.Index(range(1, 366), name="doy"),
        columns=["mean", *(f"p{p}" for p in percentiles)],
    )


def year_series(df: pd.DataFrame, column: str, year: int) -> pd.Series:
    """One year's daily values, indexed by day-of-year 1-365."""
    cal = add_calendar(df)
    return cal[cal["year"] == year].set_index("doy")[column].reindex(range(1, 366))


def anomaly(df: pd.DataFrame, column: str, year: int, clim: pd.DataFrame) -> pd.Series:
    """A year's daily departure from the baseline mean, in °C."""
    return year_series(df, column, year) - clim["mean"]


def annual_means(
    df: pd.DataFrame,
    column: str,
    days: "pd.Index | None" = None,
    min_coverage: float = 0.82,
) -> pd.Series:
    """Mean of ``column`` per calendar year, skipping years that are too sparse.

    Pass ``days`` (a set of day-of-year values) to restrict every year to the
    same slice of the calendar. That is what makes a part-finished year
    comparable: without it, a year running only to August is scored on its
    summer alone and looks far warmer than it is.
    """
    cal = add_calendar(df)
    if days is not None:
        cal = cal[cal["doy"].isin(days)]
    expected = len(days) if days is not None else 365

    grouped = cal.groupby("year")[column]
    means, counts = grouped.mean(), grouped.count()
    return means[counts >= min_coverage * expected]


def observed_days(df: pd.DataFrame, column: str, year: int) -> pd.Index:
    """The days-of-year for which ``year`` actually has a value."""
    return year_series(df, column, year).dropna().index


def summarise(df: pd.DataFrame, year: int, period: tuple[int, int], column: str = "tmax") -> dict:
    """Headline "how unusual" numbers for ``year`` against its baseline."""
    clim = climatology(df, column, period)
    values = year_series(df, column, year)
    anom = values - clim["mean"]

    lo, hi = period
    days = values.dropna().index
    history = annual_means(df, column, days=days)
    baseline_annual = history[(history.index >= lo) & (history.index <= hi)]
    year_mean = values.mean()

    # Percentile rank of this year's annual mean within the baseline years.
    rank = float((baseline_annual < year_mean).mean() * 100)
    spread = baseline_annual.std()

    return {
        "year": year,
        "column": column,
        "baseline": period,
        "baseline_n_years": int(baseline_annual.size),
        "year_mean": float(year_mean),
        "baseline_mean": float(baseline_annual.mean()),
        "anomaly": float(year_mean - baseline_annual.mean()),
        "z_score": float((year_mean - baseline_annual.mean()) / spread) if spread else float("nan"),
        "percentile_rank": rank,
        "days_observed": int(values.notna().sum()),
        "partial": bool(values.notna().sum() < 365),
        "days_above_p90": int((values > clim["p90"]).sum()),
        "days_below_p10": int((values < clim["p10"]).sum()),
        "warmest_anomaly_day": _extreme_day(anom, warmest=True),
        "coldest_anomaly_day": _extreme_day(anom, warmest=False),
    }


def _extreme_day(anom: pd.Series, warmest: bool) -> tuple[str, float] | None:
    if anom.dropna().empty:
        return None
    doy = int(anom.idxmax() if warmest else anom.idxmin())
    return REF_CALENDAR[doy - 1].strftime("%d %b"), float(anom.loc[doy])


def format_summary(stats: dict) -> str:
    """Render :func:`summarise` output as a short human-readable block."""
    lo, hi = stats["baseline"]
    label = {"tmax": "daily maximum", "tmin": "daily minimum"}.get(stats["column"], stats["column"])
    direction = "warmer" if stats["anomaly"] >= 0 else "cooler"

    lines = [
        f"{stats['year']} {label} temperature vs {lo}-{hi} baseline "
        f"({stats['baseline_n_years']} years, {stats['days_observed']} days observed)",
    ]
    if stats["partial"]:
        lines.append(
            f"  {stats['year']} is incomplete -- baseline years are cut to the same "
            f"{stats['days_observed']} calendar days so the comparison is like-for-like"
        )
    lines += [
        f"  mean {stats['year_mean']:.2f} °C  vs baseline {stats['baseline_mean']:.2f} °C",
        f"  anomaly {stats['anomaly']:+.2f} °C ({direction}), z = {stats['z_score']:+.2f}",
        f"  warmer than {stats['percentile_rank']:.0f}% of baseline years",
        f"  {stats['days_above_p90']} days above the 90th percentile, "
        f"{stats['days_below_p10']} below the 10th",
    ]
    if stats["warmest_anomaly_day"]:
        day, value = stats["warmest_anomaly_day"]
        lines.append(f"  biggest warm departure: {day} ({value:+.1f} °C)")
    if stats["coldest_anomaly_day"]:
        day, value = stats["coldest_anomaly_day"]
        lines.append(f"  biggest cold departure: {day} ({value:+.1f} °C)")
    return "\n".join(lines)
