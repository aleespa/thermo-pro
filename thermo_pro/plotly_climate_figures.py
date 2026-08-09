"""Interactive Plotly versions of the London climate charts.

Mirrors :mod:`thermo_pro.climate_figures` function for function, with the same
signatures, so the two can be swapped at a call site. The matplotlib module
remains the one the CLI uses; this one is for the dashboard.

Colour does one job here, as in the matplotlib originals: polarity. Warm
departures red, cool ones blue, baseline context grey.
"""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from thermo_pro import climate
from thermo_pro.climate import REF_CALENDAR
from thermo_pro.climate_figures import LABELS, MONTH_ABBR
from thermo_pro.plotly_style import (
    AXIS,
    BAND_INNER,
    BAND_OUTER,
    COOL,
    INK,
    MUTED,
    RECENT,
    SURFACE,
    WARM,
    apply_layout,
    band,
    joined,
    masked_band,
    month_axis,
)

HOVER_DATE = "%d %b"

# Plotly serialises Timestamps as full ISO ("2001-01-01T00:00:00"). The cumulative
# chart repeats the x axis once per baseline year, where that costs ~45% of the
# payload for precision no daily series uses. Date-only strings parse identically.
X_DAYS = REF_CALENDAR.strftime("%Y-%m-%d").tolist()


def plot_year_vs_normal(
    df: pd.DataFrame,
    year: int,
    period: tuple[int, int],
    columns: tuple[str, ...] = ("tmax", "tmin"),
    smooth: int = 7,
    clims: dict[str, pd.DataFrame] | None = None,
) -> go.Figure:
    """Daily trace against the baseline percentile envelope, one panel per column."""
    clims = clims or {}
    lo, hi = period
    x = X_DAYS

    fig = make_subplots(
        rows=len(columns), cols=1, shared_xaxes=True, vertical_spacing=0.09,
        subplot_titles=[f"{year} {LABELS.get(c, c)} vs {lo}-{hi} normal" for c in columns],
    )

    for row, column in enumerate(columns, start=1):
        clim = clims.get(column)
        if clim is None:
            clim = climate.climatology(df, column, period)
        observed = climate.year_series(df, column, year)
        line = observed.rolling(smooth, center=True, min_periods=smooth // 2).mean()

        p10, p90 = clim["p10"].to_numpy(), clim["p90"].to_numpy()
        values = line.to_numpy()
        first = row == 1

        band(fig, x, p10, p90, BAND_OUTER, f"{lo}-{hi} 10th-90th percentile",
             row=row, col=1, showlegend=first)
        band(fig, x, clim["p25"], clim["p75"], BAND_INNER, "25th-75th percentile",
             row=row, col=1, showlegend=first)
        fig.add_trace(
            go.Scatter(x=x, y=clim["p50"], mode="lines", name="baseline median",
                       legendgroup="median", showlegend=first,
                       line=dict(color=MUTED, width=1.4),
                       hovertemplate="baseline median %{y:.1f} °C<extra></extra>"),
            row=row, col=1,
        )

        above = np.greater(values, p90, where=~np.isnan(values), out=np.zeros_like(p90, dtype=bool))
        below = np.less(values, p10, where=~np.isnan(values), out=np.zeros_like(p10, dtype=bool))
        masked_band(fig, x, p90, values, above, WARM, "unusually warm",
                    row=row, col=1, showlegend=first)
        masked_band(fig, x, p10, values, below, COOL, "unusually cool",
                    row=row, col=1, showlegend=first)

        fig.add_trace(
            go.Scatter(x=x, y=values, mode="lines", name=f"{year} ({smooth}-day mean)",
                       legendgroup="year", showlegend=first,
                       line=dict(color=INK, width=1.8),
                       hovertemplate=f"{year} " + "%{y:.1f} °C<extra></extra>"),
            row=row, col=1,
        )
        fig.update_yaxes(title_text="Temperature (°C)", row=row, col=1)
        month_axis(fig, REF_CALENDAR, row=row, col=1)

    apply_layout(fig, height=380 * len(columns), unified_hover=True,
                 uirevision=f"daily-{year}-{period}")
    fig.update_xaxes(hoverformat=HOVER_DATE)
    for note in fig.layout.annotations[: len(columns)]:
        note.update(font=dict(size=13, color=INK), x=0, xanchor="left")
    return fig


def plot_monthly_anomaly(
    df: pd.DataFrame,
    year: int,
    period: tuple[int, int],
    column: str = "tmax",
    clim: pd.DataFrame | None = None,
) -> go.Figure:
    """Each month's departure from normal, against the spread of baseline years."""
    cal = climate.add_calendar(df)
    clim = climate.climatology(df, column, period) if clim is None else clim
    lo, hi = period

    cal = cal.assign(anom=cal[column].to_numpy() - clim["mean"].reindex(cal["doy"]).to_numpy())
    cal["month"] = REF_CALENDAR[cal["doy"].to_numpy() - 1].month
    monthly = cal.pivot_table(index="year", columns="month", values="anom", aggfunc="mean")

    baseline = monthly[(monthly.index >= lo) & (monthly.index <= hi)]
    selected = monthly.loc[year] if year in monthly.index else pd.Series(dtype=float)

    fig = go.Figure()
    fig.add_hline(y=0, line=dict(color=AXIS, width=1))

    # One trace for the whole cloud: sorted within each month so the cluster reads
    # as that month's distribution rather than as a hidden time axis.
    cloud_x, cloud_y, cloud_text = [], [], []
    for month in baseline.columns:
        values = baseline[month].dropna().sort_values()
        offsets = np.linspace(-0.26, 0.26, max(len(values), 1))[: len(values)]
        cloud_x += list(month + offsets)
        cloud_y += list(values.to_numpy())
        cloud_text += [str(y) for y in values.index]
    fig.add_trace(go.Scatter(
        x=cloud_x, y=cloud_y, mode="markers", name=f"individual {lo}-{hi} years",
        marker=dict(color=BAND_INNER, size=6),
        customdata=cloud_text,
        hovertemplate="%{customdata}  %{y:+.2f} °C<extra></extra>",
    ))

    stem_x, stem_y = joined([((m, m), (0, v)) for m, v in selected.dropna().items()])
    fig.add_trace(go.Scatter(
        x=stem_x, y=stem_y, mode="lines", line=dict(color=WARM, width=1.6),
        hoverinfo="skip", showlegend=False,
    ))
    fig.add_trace(go.Scatter(
        x=list(selected.dropna().index), y=list(selected.dropna().to_numpy()),
        mode="markers", name=str(year),
        marker=dict(size=13, color=[WARM if v >= 0 else COOL for v in selected.dropna()],
                    line=dict(color=SURFACE, width=2)),
        hovertemplate="%{x}  %{y:+.2f} °C<extra>" + str(year) + "</extra>",
    ))

    apply_layout(
        fig,
        title=f"{year} monthly {LABELS.get(column, column)} anomaly vs {lo}-{hi}",
        subtitle="Grey dots show where each baseline year landed in that month",
        ylabel="Departure from normal (°C)",
        height=520,
        uirevision=f"monthly-{year}-{period}-{column}",
    )
    fig.update_xaxes(tickmode="array", tickvals=list(range(1, 13)), ticktext=MONTH_ABBR,
                     range=[0.4, 12.6], showgrid=False)
    return fig


def plot_cumulative_anomaly(
    df: pd.DataFrame,
    year: int,
    period: tuple[int, int],
    column: str = "tmax",
    highlight_recent: int = 5,
    clim: pd.DataFrame | None = None,
    grid: pd.DataFrame | None = None,
) -> go.Figure:
    """Running total of daily departure, the year against the baseline bundle."""
    if grid is None:
        grid = climate.year_grid(df, column)
    if clim is None:
        clim = climate.climatology(df, column, period, grid=grid)
    lo, hi = period
    recent_lo = max(lo, hi - highlight_recent + 1)
    x = X_DAYS

    fig = go.Figure()
    fig.add_hline(y=0, line=dict(color=AXIS, width=1))

    # Two bundles rather than forty traces: the legend already groups them this
    # way, so clicking an entry toggles the bundle -- the right granularity.
    old, recent = [], []
    for baseline_year in range(lo, hi + 1):
        if baseline_year not in grid.index:
            continue
        series = grid.loc[baseline_year]
        if series.notna().sum() < 300:
            continue
        target = recent if baseline_year >= recent_lo else old
        target.append((x, (series - clim["mean"]).cumsum().to_numpy()))

    if old:
        ox, oy = joined(old)
        fig.add_trace(go.Scatter(x=ox, y=oy, mode="lines", name=f"{lo}-{recent_lo - 1} baseline years",
                                 line=dict(color=BAND_INNER, width=0.9), hoverinfo="skip"))
    if recent:
        rx, ry = joined(recent)
        fig.add_trace(go.Scatter(
            x=rx, y=ry, mode="lines",
            name=f"{recent_lo}-{hi} (most recent {hi - recent_lo + 1})",
            line=dict(color=RECENT, width=1.5), hoverinfo="skip"))

    selected = grid.loc[year] if year in grid.index else pd.Series(index=range(1, 366), dtype=float)
    cumulative = (selected - clim["mean"]).cumsum()
    final = cumulative.dropna()
    colour = WARM if (not final.empty and final.iloc[-1] >= 0) else COOL

    # Plotly has no path effects, so the halo is a wider trace underneath.
    fig.add_trace(go.Scatter(x=x, y=cumulative, mode="lines", line=dict(color=SURFACE, width=6),
                             hoverinfo="skip", showlegend=False))
    fig.add_trace(go.Scatter(
        x=x, y=cumulative, mode="lines", name=str(year), line=dict(color=colour, width=2.6),
        hovertemplate="%{y:+.0f} °C-days<extra>" + str(year) + "</extra>"))

    if not final.empty:
        end = x[int(final.index[-1]) - 1]
        fig.add_trace(go.Scatter(
            x=[end], y=[final.iloc[-1]], mode="markers", showlegend=False, hoverinfo="skip",
            marker=dict(color=colour, size=10, line=dict(color=SURFACE, width=2))))
        fig.add_annotation(x=end, y=final.iloc[-1], text=f"<b>{final.iloc[-1]:+.0f} °C-days</b>",
                           xanchor="left", xshift=10, showarrow=False,
                           font=dict(color=colour, size=12))

    apply_layout(
        fig,
        title=f"{year} running {LABELS.get(column, column)} anomaly vs {lo}-{hi}",
        subtitle=f"Each thin line is one baseline year; the {hi - recent_lo + 1} most recent are blue",
        ylabel="Cumulative departure (°C-days)",
        height=520,
        # The two baseline bundles are hoverinfo="skip", so a unified tooltip
        # shows only the selected year rather than thirty rows.
        unified_hover=True,
        uirevision=f"cumulative-{year}-{period}-{column}",
    )
    month_axis(fig, REF_CALENDAR)
    # Room at the right for the end-of-line label.
    fig.update_xaxes(range=[REF_CALENDAR[0], REF_CALENDAR[-1] + pd.Timedelta(days=44)],
                     hoverformat=HOVER_DATE)
    return fig


def plot_year_ranking(
    df: pd.DataFrame, year: int, period: tuple[int, int], column: str = "tmax"
) -> go.Figure:
    """Every year on record as a departure from the baseline mean, one highlighted."""
    lo, hi = period
    days = climate.observed_days(df, column, year)
    partial = len(days) < 365
    history = climate.annual_means(df, column, days=days if partial else None)
    reference = history[(history.index >= lo) & (history.index <= hi)].mean()
    departures = history - reference

    fig = go.Figure()
    # Shapes carry legend properties since Plotly 5.16, so the baseline span gets
    # a real clickable entry without a proxy trace standing in for it.
    fig.add_vrect(x0=lo - 0.5, x1=hi + 0.5, fillcolor=BAND_OUTER, line_width=0,
                  layer="below", name=f"{lo}-{hi} baseline", showlegend=True)
    fig.add_hline(y=0, line=dict(color=AXIS, width=1))

    fig.add_trace(go.Bar(
        x=list(departures.index), y=list(departures.to_numpy()), name="all years on record",
        marker=dict(color=BAND_INNER), width=0.35,
        hovertemplate="%{x}  %{y:+.2f} °C<extra></extra>"))

    if year in departures.index:
        value = departures.loc[year]
        colour = WARM if value >= 0 else COOL
        fig.add_trace(go.Bar(
            x=[year], y=[value], name=str(year), marker=dict(color=colour), width=0.55,
            hovertemplate="%{x}  %{y:+.2f} °C<extra></extra>"))
        fig.add_annotation(
            x=year, y=value, text=f"<b>{year}  {value:+.2f} °C</b>", showarrow=False,
            yshift=14 if value >= 0 else -14,
            yanchor="bottom" if value >= 0 else "top",
            font=dict(color=colour, size=12),
        )

    span = "Annual" if not partial else f"Jan-{MONTH_ABBR[REF_CALENDAR[int(days.max()) - 1].month - 1]}"
    subtitle = f"Zero is the {lo}-{hi} average"
    if partial:
        subtitle += f"; every year cut to the same {len(days)} days as {year}"
    apply_layout(
        fig,
        title=f"{span} mean {LABELS.get(column, column)} temperature, every year on record",
        subtitle=subtitle,
        ylabel="Departure from baseline mean (°C)",
        xlabel="Year",
        height=520,
        uirevision=f"ranking-{year}-{period}-{column}",
    )
    fig.update_layout(barmode="overlay", bargap=0)
    fig.update_xaxes(showgrid=False)
    return fig
