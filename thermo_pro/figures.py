"""Plots for the indoor ThermoPro sensor log.

``plot_daily_range``        the daily min-max envelope and its trend over the record
``plot_diurnal_profiles``   the average shape of a day, faceted by season
``plot_joint_density``      temperature against humidity, as density rather than dots
``plot_indoor_vs_outdoor``  the indoor record against London outdoors, and the gap

The sensor logs a reading a minute, so a scatter of the raw points is a solid
blob of ink -- these use daily aggregates and 2-D density instead.
"""

import matplotlib.colors as mcolors
import numpy as np
import pandas as pd

from thermo_pro.data import HUMIDITY, TEMP
from thermo_pro.style import (
    AXIS,
    BAND_INNER,
    BAND_OUTER,
    COOL,
    INK,
    MUTED,
    SEASONS,
    SEQUENTIAL,
    SURFACE,
    WARM,
    date_axis,
    figure,
    hour_axis,
    legend_below,
    style_axes,
)

UNITS = {TEMP: "Temperature (°C)", HUMIDITY: "Relative humidity (%)"}
SHORT = {TEMP: "temperature", HUMIDITY: "humidity"}
DENSITY_CMAP = mcolors.LinearSegmentedColormap.from_list("seq_blue", SEQUENTIAL)
MONTH_ABBR = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
              "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _shades(base: str, n: int) -> list[tuple]:
    """``n`` ordered steps of one hue, light to full strength.

    Blending toward the surface rather than reaching for new hues keeps an
    ordered set ordered -- and keeps the palette to one hue per season.
    """
    rgb = np.array(mcolors.to_rgb(base))
    return [tuple(1 - (1 - rgb) * t) for t in np.linspace(0.55, 1.0, n)]


def _label(column: str) -> str:
    return UNITS.get(column, column)


def plot_daily_range(df: pd.DataFrame, column: str = TEMP, smooth: int = 7):
    """Daily min-max envelope with the daily mean and its rolling trend."""
    daily = df[column].resample("D")
    low, high, mean = daily.min(), daily.max(), daily.mean()
    trend = mean.rolling(smooth, center=True, min_periods=smooth // 2).mean()

    fig, ax = figure(figsize=(12, 5.5))
    ax.fill_between(low.index, low, high, color=BAND_OUTER, lw=0, zorder=1,
                    label="daily min-max")
    ax.plot(mean.index, mean, color=BAND_INNER, lw=1.0, zorder=2, label="daily mean")
    ax.plot(trend.index, trend, color=COOL, lw=2.2, zorder=3, solid_capstyle="round",
            label=f"{smooth}-day mean")

    span = f"{low.index.min():%d %b %Y} to {low.index.max():%d %b %Y}"
    style_axes(ax, _label(column), f"Indoor {SHORT.get(column, column)} over the record", span)
    date_axis(ax)
    legend_below(fig, ax, ncol=3)
    return fig


def _place_labels(ax, items: list[tuple[float, str, tuple]], min_gap_frac: float = 0.06) -> None:
    """Write end-of-line labels, nudged apart so near-equal curves stay readable."""
    if not items:
        return
    low, high = ax.get_ylim()
    min_gap = (high - low) * min_gap_frac

    items = sorted(items, key=lambda item: item[0])
    placed = [items[0][0]]
    for value, _, _ in items[1:]:
        placed.append(max(value, placed[-1] + min_gap))

    for y, (value, text, colour) in zip(placed, items):
        ax.annotate(
            text,
            xy=(23, value),
            xytext=(24.2, y),
            color=colour,
            fontsize=9,
            fontweight="bold",
            va="center",
        )


def plot_diurnal_profiles(df: pd.DataFrame, column: str = TEMP, min_days: int = 5):
    """The average shape of a day, one panel per season.

    Every month is ghosted in grey in every panel, so each season is read
    against the whole year rather than against its own three months alone.

    Month-hours backed by fewer than ``min_days`` days are dropped. The log has
    gaps, and without this a month present for a single morning contributes a
    stub curve that looks like a real profile.
    """
    stacked = df.assign(month=df.index.month, hour=df.index.hour)
    hourly = stacked.pivot_table(index="hour", columns="month", values=column, aggfunc="mean")
    days = stacked.assign(day=df.index.normalize()).pivot_table(
        index="hour", columns="month", values="day", aggfunc="nunique"
    )
    hourly = hourly.where(days >= min_days).reindex(index=range(24), columns=range(1, 13))

    fig, axes = figure(nrows=2, ncols=2, figsize=(12, 7.5), sharex=True, sharey=True)
    pending = []
    for ax, (season, months, colour) in zip(axes.ravel(), SEASONS):
        for other in hourly.columns:
            ax.plot(hourly.index, hourly[other], color=BAND_INNER, lw=0.9, zorder=1)

        labels = []
        for shade, month in zip(_shades(colour, len(months)), months):
            series = hourly[month].dropna()
            if series.empty:
                continue
            ax.plot(series.index, series, color=shade, lw=2.0, zorder=3,
                    solid_capstyle="round")
            # Direct labels beat a legend here: four panels would otherwise need
            # four legends of three entries each.
            labels.append((series.iloc[-1], MONTH_ABBR[month - 1], shade))
        pending.append((ax, labels))

        style_axes(ax, _label(column) if ax in axes[:, 0] else "", season)
        hour_axis(ax)
        ax.set_xlim(0, 27)

    # Labels go on after the shared y-limit settles, or the spacing is computed
    # against a range that later changes.
    for ax, labels in pending:
        _place_labels(ax, labels)

    for ax in axes[-1]:
        ax.set_xlabel("Hour of day", color=MUTED, fontsize=10)
    axes[0, 0].plot([], [], color=BAND_INNER, lw=0.9, label="all twelve months, for reference")
    legend_below(fig, axes[0, 0], ncol=1)
    fig.suptitle(f"Average indoor {SHORT.get(column, column)} through the day, by season",
                 color=INK, fontsize=13, x=0.008, ha="left")
    return fig


def plot_joint_density(df: pd.DataFrame, gridsize: int = 42):
    """Temperature against humidity as a density, faceted by season.

    At a reading a minute a scatter is one opaque blob, so this bins the points
    and shades by count -- a single hue, light to dark, on a shared scale so the
    four panels are comparable.
    """
    data = df[[TEMP, HUMIDITY]].dropna()
    month = data.index.month
    extent = (data[TEMP].min(), data[TEMP].max(), data[HUMIDITY].min(), data[HUMIDITY].max())

    fig, axes = figure(nrows=2, ncols=2, figsize=(12, 8), sharex=True, sharey=True)
    panels = []
    for ax, (season, months, _) in zip(axes.ravel(), SEASONS):
        subset = data[np.isin(month, months)]
        # The whole year as a flat grey footprint behind each season. Drawn as
        # bins rather than points: 475k dots renders as speckle, not a shape.
        ax.hexbin(data[TEMP], data[HUMIDITY], gridsize=gridsize, mincnt=1, linewidths=0,
                  cmap=mcolors.ListedColormap([BAND_OUTER]), extent=extent, zorder=1)
        if not subset.empty:
            panels.append(
                ax.hexbin(subset[TEMP], subset[HUMIDITY], gridsize=gridsize, cmap=DENSITY_CMAP,
                          mincnt=1, linewidths=0, extent=extent, zorder=2)
            )
        style_axes(ax, "Relative humidity (%)" if ax in axes[:, 0] else "", season)

    # One shared scale, otherwise a sparse season looks as dense as a full one.
    vmax = max((p.get_array().max() for p in panels), default=1)
    for p in panels:
        p.set_clim(0, vmax)

    for ax in axes[-1]:
        ax.set_xlabel("Temperature (°C)", color=MUTED, fontsize=10)
    bar = fig.colorbar(panels[0], ax=axes, location="bottom", shrink=0.4, pad=0.02,
                       aspect=40, label="readings per bin")
    bar.outline.set_visible(False)
    bar.ax.tick_params(colors=MUTED, labelsize=9, length=3, width=0.8)
    bar.set_label("readings per bin", color=MUTED, fontsize=9)
    fig.suptitle("Indoor temperature against humidity, by season — grey is the whole year",
                 color=INK, fontsize=13, x=0.008, ha="left")
    return fig


def plot_indoor_vs_outdoor(df: pd.DataFrame, outdoor: pd.DataFrame):
    """The indoor record against London outdoors, and the gap between them.

    ``outdoor`` is a daily ``tmax``/``tmin`` frame from :mod:`thermo_pro.climate_sources`.
    """
    daily = df[TEMP].resample("D")
    inside = pd.DataFrame({"low": daily.min(), "high": daily.max(), "mean": daily.mean()})
    out = outdoor.reindex(inside.index)
    out_mean = out[["tmax", "tmin"]].mean(axis=1)

    fig, axes = figure(nrows=2, ncols=1, figsize=(12, 8), sharex=True,
                       height_ratios=[2, 1])
    top, bottom = axes

    top.fill_between(out.index, out["tmin"], out["tmax"], color=BAND_OUTER, lw=0, zorder=1,
                     label="London outdoor min-max")
    top.plot(out.index, out_mean, color=MUTED, lw=1.2, zorder=2, label="London outdoor mean")
    top.fill_between(inside.index, inside["low"], inside["high"], color=COOL, alpha=0.18,
                     lw=0, zorder=3, label="indoor min-max")
    top.plot(inside.index, inside["mean"], color=COOL, lw=2.0, zorder=4,
             solid_capstyle="round", label="indoor mean")
    style_axes(top, "Temperature (°C)", "Indoor sensor against London outdoors")

    gap = inside["mean"] - out_mean
    warmer, cooler = (gap >= 0).fillna(False), (gap < 0).fillna(False)
    bottom.axhline(0, color=AXIS, lw=1, zorder=2)
    # Only label a side that actually appears -- a swatch for an absent colour
    # reads as "there are cooler days somewhere in here" when there are none.
    bottom.fill_between(gap.index, 0, gap, where=warmer, color=WARM, alpha=0.55, lw=0,
                        zorder=1, label="indoor warmer" if warmer.any() else None)
    bottom.fill_between(gap.index, 0, gap, where=cooler, color=COOL, alpha=0.55, lw=0,
                        zorder=1, label="indoor cooler" if cooler.any() else None)
    bottom.plot(gap.index, gap, color=INK, lw=1.0, zorder=3)
    style_axes(bottom, "Difference (°C)", "",
               f"Indoor minus outdoor daily mean; median {gap.median():+.1f} °C")
    date_axis(bottom)

    handles = top.get_legend_handles_labels()[0] + bottom.get_legend_handles_labels()[0]
    labels = top.get_legend_handles_labels()[1] + bottom.get_legend_handles_labels()[1]
    fig.legend(handles, labels, loc="outside lower center", ncol=6, frameon=False,
               fontsize=9, labelcolor=MUTED, borderaxespad=0.8, columnspacing=2.2)
    return fig
