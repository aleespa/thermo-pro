"""Interactive Plotly versions of the indoor sensor charts.

Mirrors :mod:`thermo_pro.figures` function for function. The matplotlib module
stays the one the CLI uses; this one is for the dashboard.

The sensor log is ~575k rows, so **nothing here sends raw readings to the
browser**. Every chart aggregates server-side first: daily resamples, an hourly
pivot, and a numpy 2-D histogram. That last one matters -- ``go.Histogram2d``
would bin client-side and ship all 475k points over the websocket.
"""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from thermo_pro.data import HUMIDITY, TEMP
from thermo_pro.figures import MONTH_ABBR, SHORT, UNITS
from thermo_pro.plotly_style import (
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
    apply_layout,
    band,
    hour_axis,
    joined,
    link_axes,
    masked_band,
    shades,
)


def _label(column: str) -> str:
    return UNITS.get(column, column)


def plot_daily_range(df: pd.DataFrame, column: str = TEMP, smooth: int = 7) -> go.Figure:
    """Daily min-max envelope with the daily mean and its rolling trend."""
    daily = df[column].resample("D")
    low, high, mean = daily.min(), daily.max(), daily.mean()
    trend = mean.rolling(smooth, center=True, min_periods=smooth // 2).mean()

    fig = go.Figure()
    band(fig, low.index, low.to_numpy(), high.to_numpy(), BAND_OUTER, "daily min-max")
    fig.add_trace(go.Scatter(x=mean.index, y=mean, mode="lines", name="daily mean",
                             line=dict(color=BAND_INNER, width=1),
                             hovertemplate="mean %{y:.1f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=trend.index, y=trend, mode="lines", name=f"{smooth}-day mean",
                             line=dict(color=COOL, width=2.2),
                             hovertemplate=f"{smooth}-day %{{y:.1f}}<extra></extra>"))

    apply_layout(
        fig,
        title=f"Indoor {SHORT.get(column, column)} over the record",
        subtitle=f"{low.index.min():%d %b %Y} to {low.index.max():%d %b %Y}",
        ylabel=_label(column),
        height=520,
        unified_hover=True,
        uirevision=f"daily-range-{column}",
    )
    fig.update_xaxes(hoverformat="%d %b %Y")
    return fig


def plot_diurnal_profiles(df: pd.DataFrame, column: str = TEMP, min_days: int = 5) -> go.Figure:
    """The average shape of a day, one panel per season, all months ghosted behind."""
    stacked = df.assign(month=df.index.month, hour=df.index.hour)
    hourly = stacked.pivot_table(index="hour", columns="month", values=column, aggfunc="mean")
    days = stacked.assign(day=df.index.normalize()).pivot_table(
        index="hour", columns="month", values="day", aggfunc="nunique"
    )
    hourly = hourly.where(days >= min_days).reindex(index=range(24), columns=range(1, 13))

    fig = make_subplots(rows=2, cols=2, subplot_titles=[s[0] for s in SEASONS],
                        horizontal_spacing=0.07, vertical_spacing=0.12)

    # Plotly resolves no axis range server-side, so the label solver needs one.
    finite = hourly.to_numpy(dtype=float)
    finite = finite[np.isfinite(finite)]
    pad = (finite.max() - finite.min()) * 0.06 if finite.size else 1.0
    y_range = (finite.min() - pad, finite.max() + pad) if finite.size else (0.0, 1.0)

    for index, (season, months, colour) in enumerate(SEASONS):
        row, col = divmod(index, 2)
        row, col = row + 1, col + 1

        ghosts = [(hourly.index.to_numpy(), hourly[m].to_numpy()) for m in hourly.columns]
        gx, gy = joined(ghosts)
        fig.add_trace(go.Scatter(x=gx, y=gy, mode="lines", name="all twelve months, for reference",
                                 line=dict(color=BAND_INNER, width=0.9), hoverinfo="skip",
                                 legendgroup="ghosts", showlegend=index == 0),
                      row=row, col=col)

        labels = []
        for shade, month in zip(shades(colour, len(months)), months):
            series = hourly[month].dropna()
            if series.empty:
                continue
            fig.add_trace(go.Scatter(
                x=series.index, y=series.to_numpy(), mode="lines", name=MONTH_ABBR[month - 1],
                line=dict(color=shade, width=2), legendgroup=season, showlegend=False,
                hovertemplate=f"{MONTH_ABBR[month - 1]} " + "%{y:.1f}<extra></extra>"),
                row=row, col=col)
            labels.append((series.iloc[-1], MONTH_ABBR[month - 1], shade))

        for y, (_, text, shade) in _spread(labels, y_range):
            fig.add_annotation(x=24.2, y=y, text=f"<b>{text}</b>", showarrow=False,
                               xanchor="left", font=dict(color=shade, size=11),
                               row=row, col=col)

        hour_axis(fig, row=row, col=col)
        fig.update_xaxes(range=[0, 27], row=row, col=col)
        fig.update_yaxes(range=list(y_range), row=row, col=col)
        if col == 1:
            fig.update_yaxes(title_text=_label(column), row=row, col=col)
        if row == 2:
            fig.update_xaxes(title_text="Hour of day", row=row, col=col)

    link_axes(fig, 2, 2)
    apply_layout(
        fig,
        title=f"Average indoor {SHORT.get(column, column)} through the day, by season",
        height=760,
        uirevision=f"diurnal-{column}",
    )
    for note in fig.layout.annotations[:4]:
        note.update(font=dict(size=13, color=INK), x=note.x, xanchor="center")
    return fig


def _spread(labels, y_range, min_gap_frac: float = 0.06):
    """Greedy de-collision for end-of-line labels, against a known y-range.

    The matplotlib original reads ``ax.get_ylim()`` after drawing; here the range
    is set explicitly beforehand and passed in.
    """
    if not labels:
        return []
    min_gap = (y_range[1] - y_range[0]) * min_gap_frac
    ordered = sorted(labels, key=lambda item: item[0])
    placed = [ordered[0][0]]
    for value, _, _ in ordered[1:]:
        placed.append(max(value, placed[-1] + min_gap))
    return list(zip(placed, ordered))


def plot_joint_density(df: pd.DataFrame, gridsize: int = 42) -> go.Figure:
    """Temperature against humidity as a binned density, faceted by season.

    Binned with numpy rather than ``go.Histogram2d`` so the browser receives
    ``gridsize**2`` counts instead of every reading. The bin edges are shared
    across all four panels, which is what ``extent=`` did in the matplotlib
    version, so the grids line up and one colour scale is meaningful.
    """
    data = df[[TEMP, HUMIDITY]].dropna()
    month = data.index.month
    edges = [
        [float(data[TEMP].min()), float(data[TEMP].max())],
        [float(data[HUMIDITY].min()), float(data[HUMIDITY].max())],
    ]

    def binned(frame):
        counts, xe, ye = np.histogram2d(
            frame[TEMP].to_numpy(), frame[HUMIDITY].to_numpy(), bins=gridsize, range=edges
        )
        counts[counts == 0] = np.nan  # mincnt=1: empty bins stay transparent
        centres = lambda e: (e[:-1] + e[1:]) / 2  # noqa: E731
        return counts.T, centres(xe), centres(ye)

    whole_year, cx, cy = binned(data)
    footprint = np.where(np.isnan(whole_year), np.nan, 1.0)

    fig = make_subplots(rows=2, cols=2, subplot_titles=[s[0] for s in SEASONS],
                        horizontal_spacing=0.07, vertical_spacing=0.12)

    for index, (season, months, _) in enumerate(SEASONS):
        row, col = divmod(index, 2)
        row, col = row + 1, col + 1

        # The whole year as a flat grey footprint behind each season.
        fig.add_trace(go.Heatmap(
            z=footprint, x=cx, y=cy, showscale=False, hoverinfo="skip",
            colorscale=[[0, BAND_OUTER], [1, BAND_OUTER]]), row=row, col=col)

        subset = data[np.isin(month, months)]
        if not subset.empty:
            counts, _, _ = binned(subset)
            fig.add_trace(go.Heatmap(
                z=counts, x=cx, y=cy, coloraxis="coloraxis",
                # A bare % is literal in a hovertemplate; %% would print twice.
                hovertemplate="%{x:.1f} °C, %{y:.0f}%<br>%{z:.0f} readings<extra></extra>"),
                row=row, col=col)

        if col == 1:
            fig.update_yaxes(title_text="Relative humidity (%)", row=row, col=col)
        if row == 2:
            fig.update_xaxes(title_text="Temperature (°C)", row=row, col=col)

    link_axes(fig, 2, 2)
    apply_layout(
        fig,
        title="Indoor temperature against humidity, by season — grey is the whole year",
        height=780,
        uirevision="density",
    )
    fig.update_layout(coloraxis=dict(
        colorscale=SEQUENTIAL,
        colorbar=dict(orientation="h", y=-0.1, yanchor="top", x=0.5, xanchor="center",
                      thickness=12, len=0.4, outlinewidth=0,
                      title=dict(text="readings per bin", font=dict(color=MUTED, size=11)),
                      tickfont=dict(color=MUTED, size=10)),
    ))
    for note in fig.layout.annotations[:4]:
        note.update(font=dict(size=13, color=INK))
    return fig


def plot_indoor_vs_outdoor(df: pd.DataFrame, outdoor: pd.DataFrame) -> go.Figure:
    """The indoor record against London outdoors, and the gap between them."""
    daily = df[TEMP].resample("D")
    inside = pd.DataFrame({"low": daily.min(), "high": daily.max(), "mean": daily.mean()})
    out = outdoor.reindex(inside.index)
    out_mean = out[["tmax", "tmin"]].mean(axis=1)

    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.66, 0.34],
                        vertical_spacing=0.1,
                        subplot_titles=["Indoor sensor against London outdoors", ""])

    band(fig, out.index, out["tmin"].to_numpy(), out["tmax"].to_numpy(), BAND_OUTER,
         "London outdoor min-max", row=1, col=1)
    fig.add_trace(go.Scatter(x=out.index, y=out_mean, mode="lines", name="London outdoor mean",
                             line=dict(color=MUTED, width=1.2),
                             hovertemplate="outdoor %{y:.1f} °C<extra></extra>"), row=1, col=1)
    band(fig, inside.index, inside["low"].to_numpy(), inside["high"].to_numpy(), COOL,
         "indoor min-max", opacity=0.18, row=1, col=1)
    fig.add_trace(go.Scatter(x=inside.index, y=inside["mean"], mode="lines", name="indoor mean",
                             line=dict(color=COOL, width=2),
                             hovertemplate="indoor %{y:.1f} °C<extra></extra>"), row=1, col=1)

    gap = inside["mean"] - out_mean
    warmer, cooler = (gap >= 0).fillna(False), (gap < 0).fillna(False)
    zeros = np.zeros(len(gap))
    # Only label a side that occurs -- a swatch for an absent colour reads as
    # "there are cooler days in here somewhere" when there are none.
    masked_band(fig, gap.index, zeros, gap.to_numpy(), warmer, WARM, "indoor warmer",
                row=2, col=1, showlegend=bool(warmer.any()))
    masked_band(fig, gap.index, zeros, gap.to_numpy(), cooler, COOL, "indoor cooler",
                row=2, col=1, showlegend=bool(cooler.any()))
    fig.add_trace(go.Scatter(x=gap.index, y=gap, mode="lines", showlegend=False,
                             line=dict(color=INK, width=1),
                             hovertemplate="gap %{y:+.1f} °C<extra></extra>"), row=2, col=1)
    fig.add_hline(y=0, line=dict(color=AXIS, width=1), row=2, col=1)

    fig.update_yaxes(title_text="Temperature (°C)", row=1, col=1)
    fig.update_yaxes(title_text="Difference (°C)", row=2, col=1)
    apply_layout(fig, height=760, unified_hover=True, uirevision="indoor-outdoor")
    fig.update_xaxes(hoverformat="%d %b %Y")
    fig.layout.annotations[0].update(font=dict(size=15, color=INK), x=0, xanchor="left")
    fig.add_annotation(
        text=f"Indoor minus outdoor daily mean; median {gap.median():+.1f} °C",
        xref="paper", yref="paper", x=0, y=0.30, xanchor="left", yanchor="bottom",
        showarrow=False, font=dict(color=MUTED, size=11))
    return fig
