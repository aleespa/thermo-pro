"""Plots that answer "how unusual was this year?" for London temperatures.

Four views, coarse to fine:

``plot_year_ranking``       where the year sits among every year on record
``plot_cumulative_anomaly`` how the year's departure accumulated month by month
``plot_monthly_anomaly``    which months were unusual, against the spread of baseline years
``plot_year_vs_normal``     the day-by-day trace against the baseline envelope

Colour is used for one job only: polarity. Warm departures are red, cool ones
blue, baseline context is neutral grey.
"""

import matplotlib.dates as mdates
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from thermo_pro import climate
from thermo_pro.climate import REF_CALENDAR

SURFACE = "#fcfcfb"
INK = "#0b0b0b"
SECONDARY = "#52514e"
MUTED = "#898781"
GRID = "#e1e0d9"
AXIS = "#c3c2b7"

WARM = "#e34948"  # diverging warm pole
COOL = "#2a78d6"  # diverging cool pole
# A lighter step of the same blue for the recent-years bundle, so it stays
# clearly blue without competing with COOL when the selected year is a cool one.
RECENT = "#5598e7"
BAND_OUTER = "#eceae4"
BAND_INNER = "#d8d7cf"

LABELS = {"tmax": "daily maximum", "tmin": "daily minimum"}
MONTH_ABBR = [d.strftime("%b") for d in REF_CALENDAR if d.day == 1]


def _style(ax, ylabel: str, title: str, subtitle: str = "") -> None:
    """Recessive chrome: hairline solid grid, muted axes, no top/right spines."""
    ax.set_facecolor(SURFACE)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(AXIS)
    ax.spines[["left", "bottom"]].set_linewidth(0.8)
    ax.tick_params(colors=MUTED, labelsize=9, length=3, width=0.8)
    ax.grid(True, color=GRID, lw=0.7, ls="-", zorder=0)
    ax.set_axisbelow(True)
    ax.set_ylabel(ylabel, color=SECONDARY, fontsize=10)
    if title:
        # The subtitle sits just above the axes, so the title has to clear it.
        ax.set_title(title, color=INK, fontsize=12, loc="left", pad=30 if subtitle else 8)
    if subtitle:
        ax.annotate(
            subtitle,
            xy=(0, 1),
            xycoords="axes fraction",
            xytext=(0, 8),
            textcoords="offset points",
            color=MUTED,
            fontsize=9,
            va="bottom",
        )


def _month_axis(ax) -> None:
    # Fixed ticks rather than a locator: callers widen the x-limit to make room
    # for end-of-line labels, and a locator would invent months out there.
    ax.set_xticks(REF_CALENDAR[REF_CALENDAR.day == 1])
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    ax.set_xlim(REF_CALENDAR[0], REF_CALENDAR[-1])


def _legend_below(fig, ax, ncol: int) -> None:
    """One legend for the whole figure, in its own row under the plot.

    ``outside lower center`` makes the constrained layout engine reserve the
    space, so the legend never lands on the data or gets clipped on save.
    """
    handles, labels = ax.get_legend_handles_labels()
    fig.legend(
        handles,
        labels,
        loc="outside lower center",
        ncol=ncol,
        frameon=False,
        fontsize=9,
        labelcolor=SECONDARY,
        borderaxespad=0.8,
        columnspacing=2.2,
        handletextpad=0.7,
    )


def plot_year_vs_normal(
    df: pd.DataFrame,
    year: int,
    period: tuple[int, int],
    columns: tuple[str, ...] = ("tmax", "tmin"),
    smooth: int = 7,
):
    """Daily trace for ``year`` against the baseline percentile envelope.

    One panel per column. Red/blue shading marks the stretches where the year
    left the baseline 10th-90th band -- the genuinely unusual spells.
    """
    fig, axes = plt.subplots(
        len(columns), 1, figsize=(12, 4.2 * len(columns)), sharex=True, facecolor=SURFACE,
        layout="constrained",
    )
    axes = np.atleast_1d(axes)
    x = REF_CALENDAR
    lo, hi = period

    for ax, column in zip(axes, columns):
        clim = climate.climatology(df, column, period)
        observed = climate.year_series(df, column, year)
        # The bands already pool a +/-7 day window, so smoothing the year to
        # match keeps the two comparable rather than pitting noise against a mean.
        line = observed.rolling(smooth, center=True, min_periods=smooth // 2).mean()

        p10, p90 = clim["p10"].to_numpy(), clim["p90"].to_numpy()
        values = line.to_numpy()

        ax.fill_between(x, p10, p90, color=BAND_OUTER, lw=0, zorder=1,
                        label=f"{lo}-{hi} 10th-90th percentile")
        ax.fill_between(x, clim["p25"], clim["p75"], color=BAND_INNER, lw=0, zorder=2,
                        label="25th-75th percentile")
        ax.plot(x, clim["p50"], color=MUTED, lw=1.4, zorder=3, label="baseline median")

        above = np.greater(values, p90, where=~np.isnan(values), out=np.zeros_like(p90, dtype=bool))
        below = np.less(values, p10, where=~np.isnan(values), out=np.zeros_like(p10, dtype=bool))
        ax.fill_between(x, p90, values, where=above, color=WARM, alpha=0.55, lw=0, zorder=4,
                        label="unusually warm")
        ax.fill_between(x, p10, values, where=below, color=COOL, alpha=0.55, lw=0, zorder=4,
                        label="unusually cool")

        ax.plot(x, values, color=INK, lw=1.8, zorder=5,
                label=f"{year} ({smooth}-day mean)", solid_capstyle="round")

        _style(ax, "Temperature (°C)", f"{year} {LABELS.get(column, column)} vs {lo}-{hi} normal")
        _month_axis(ax)

    _legend_below(fig, axes[0], ncol=6)
    return fig


def plot_monthly_anomaly(df: pd.DataFrame, year: int, period: tuple[int, int], column: str = "tmax"):
    """Each month's departure from normal, shown against the baseline spread.

    Grey dots are the individual baseline years, so an unusual month is one
    where the highlighted marker sits clear of the grey cloud.
    """
    cal = climate.add_calendar(df)
    clim = climate.climatology(df, column, period)
    lo, hi = period

    # Departure from the day-of-year baseline mean, then averaged per month.
    cal = cal.assign(anom=cal[column].to_numpy() - clim["mean"].reindex(cal["doy"]).to_numpy())
    cal["month"] = REF_CALENDAR[cal["doy"].to_numpy() - 1].month
    monthly = cal.pivot_table(index="year", columns="month", values="anom", aggfunc="mean")

    baseline = monthly[(monthly.index >= lo) & (monthly.index <= hi)]
    selected = monthly.loc[year] if year in monthly.index else pd.Series(dtype=float)

    fig, ax = plt.subplots(figsize=(12, 5.5), facecolor=SURFACE, layout="constrained")
    ax.axhline(0, color=AXIS, lw=1, zorder=1)

    # Spread the baseline years evenly across a narrow band instead of jittering
    # randomly -- deterministic, and no accidental clumping.
    # Spread each month's baseline years low-to-high across a narrow band, so the
    # cluster reads as that month's distribution rather than as a hidden time axis.
    for month in baseline.columns:
        values = np.sort(baseline[month].dropna().to_numpy())
        offsets = np.linspace(-0.26, 0.26, max(values.size, 1))[: values.size]
        ax.plot(month + offsets, values, ls="none", marker="o", ms=3.5,
                mfc=BAND_INNER, mec="none", alpha=0.85, zorder=2)
    ax.plot([], [], ls="none", marker="o", ms=3.5, mfc=BAND_INNER, mec="none",
            label=f"individual {lo}-{hi} years")

    for month, value in selected.dropna().items():
        ax.vlines(month, 0, value, color=WARM if value >= 0 else COOL, lw=1.6, zorder=3)
        ax.plot(month, value, marker="o", ms=9, mfc=WARM if value >= 0 else COOL,
                mec=SURFACE, mew=2, zorder=4)
    ax.plot([], [], ls="none", marker="o", ms=9, mfc=WARM, mec=SURFACE, mew=2, label=f"{year}")

    ax.set_xticks(range(1, 13))
    ax.set_xticklabels(MONTH_ABBR)
    ax.set_xlim(0.4, 12.6)
    _style(ax, "Departure from normal (°C)",
           f"{year} monthly {LABELS.get(column, column)} anomaly vs {lo}-{hi}",
           "Grey dots show where each baseline year landed in that month")
    ax.grid(axis="x", visible=False)
    _legend_below(fig, ax, ncol=2)
    return fig


def plot_cumulative_anomaly(
    df: pd.DataFrame,
    year: int,
    period: tuple[int, int],
    column: str = "tmax",
    highlight_recent: int = 5,
):
    """Running total of daily departure from normal, year against baseline.

    The slope is what to read: a rising line means a run of warm days. Where
    the bold line leaves the bundle, the year stopped being ordinary.

    The ``highlight_recent`` most recent baseline years are drawn in blue, so
    the selected year can be read against the recent past as well as against
    the full baseline.
    """
    clim = climate.climatology(df, column, period)
    lo, hi = period
    recent_lo = max(lo, hi - highlight_recent + 1)
    x = REF_CALENDAR

    fig, ax = plt.subplots(figsize=(12, 5.5), facecolor=SURFACE, layout="constrained")
    ax.axhline(0, color=AXIS, lw=1, zorder=1)

    for baseline_year in range(lo, hi + 1):
        series = climate.year_series(df, column, baseline_year)
        if series.notna().sum() < 300:
            continue
        recent = baseline_year >= recent_lo
        ax.plot(
            x,
            (series - clim["mean"]).cumsum(),
            color=RECENT if recent else BAND_INNER,
            lw=1.5 if recent else 0.9,
            alpha=0.9 if recent else 1.0,
            zorder=3 if recent else 2,
        )
    if recent_lo > lo:
        ax.plot([], [], color=BAND_INNER, lw=0.9, label=f"{lo}-{recent_lo - 1} baseline years")
    ax.plot([], [], color=RECENT, lw=1.5, label=f"{recent_lo}-{hi} (most recent {hi - recent_lo + 1})")

    cumulative = (climate.year_series(df, column, year) - clim["mean"]).cumsum()
    final = cumulative.dropna()
    colour = WARM if (not final.empty and final.iloc[-1] >= 0) else COOL
    # Surface halo so the selected year stays separable from the blue bundle
    # even when it is itself a cool year and takes the same hue.
    ax.plot(x, cumulative, color=colour, lw=2.6, zorder=4, label=f"{year}",
            solid_capstyle="round",
            path_effects=[pe.Stroke(linewidth=5.0, foreground=SURFACE), pe.Normal()])

    if not final.empty:
        end_doy = int(final.index[-1])
        ax.plot(x[end_doy - 1], final.iloc[-1], marker="o", ms=8, mfc=colour, mec=SURFACE,
                mew=2, zorder=5)
        ax.annotate(
            f"{final.iloc[-1]:+.0f} °C-days",
            xy=(x[end_doy - 1], final.iloc[-1]),
            xytext=(8, 0),
            textcoords="offset points",
            color=colour,
            fontsize=10,
            fontweight="bold",
            va="center",
        )

    _style(ax, "Cumulative departure (°C-days)",
           f"{year} running {LABELS.get(column, column)} anomaly vs {lo}-{hi}",
           f"Each thin line is one baseline year; the {hi - recent_lo + 1} most recent are blue")
    _month_axis(ax)
    # Room at the right for the end-of-line value label.
    ax.set_xlim(REF_CALENDAR[0], REF_CALENDAR[-1] + pd.Timedelta(days=44))
    _legend_below(fig, ax, ncol=3)
    return fig


def plot_year_ranking(df: pd.DataFrame, year: int, period: tuple[int, int], column: str = "tmax"):
    """Every year on record as a departure from the baseline mean, one highlighted."""
    lo, hi = period
    # If the selected year is still running, score every year on the same slice of
    # the calendar -- otherwise a year ending in August is judged on its summer.
    days = climate.observed_days(df, column, year)
    partial = len(days) < 365
    history = climate.annual_means(df, column, days=days if partial else None)
    reference = history[(history.index >= lo) & (history.index <= hi)].mean()
    departures = history - reference

    fig, ax = plt.subplots(figsize=(12, 5.5), facecolor=SURFACE, layout="constrained")
    ax.axhline(0, color=AXIS, lw=1, zorder=2)

    # Emphasis: the record recedes to grey, only the selected year takes colour.
    ax.vlines(departures.index, 0, departures.to_numpy(), color=BAND_INNER, lw=2.2, zorder=3)
    ax.plot([], [], color=BAND_INNER, lw=2.2, label="all years on record")

    if year in departures.index:
        value = departures.loc[year]
        colour = WARM if value >= 0 else COOL
        ax.vlines(year, 0, value, color=colour, lw=2.6, zorder=4)
        ax.plot(year, value, ls="none", marker="o", ms=9, mfc=colour, mec=SURFACE, mew=2,
                zorder=5, label=f"{year}")
        # Keep the label inside the axes when the year sits near either edge.
        edge = 4
        ha = "center"
        if year > departures.index.max() - edge:
            ha = "right"
        elif year < departures.index.min() + edge:
            ha = "left"
        ax.annotate(
            f"{year}  {value:+.2f} °C",
            xy=(year, value),
            xytext=(0, 12 if value >= 0 else -12),
            textcoords="offset points",
            color=colour,
            fontsize=10,
            fontweight="bold",
            ha=ha,
            va="bottom" if value >= 0 else "top",
        )

    ax.axvspan(lo - 0.5, hi + 0.5, color=BAND_OUTER, zorder=1, label=f"{lo}-{hi} baseline")
    ax.margins(y=0.16)

    span = "Annual" if not partial else f"Jan-{MONTH_ABBR[REF_CALENDAR[int(days.max()) - 1].month - 1]}"
    subtitle = f"Zero is the {lo}-{hi} average"
    if partial:
        subtitle += f"; every year cut to the same {len(days)} days as {year}"
    _style(ax, "Departure from baseline mean (°C)",
           f"{span} mean {LABELS.get(column, column)} temperature, every year on record",
           subtitle)
    ax.grid(axis="x", visible=False)
    ax.set_xlabel("Year", color=SECONDARY, fontsize=10)
    _legend_below(fig, ax, ncol=3)
    return fig
