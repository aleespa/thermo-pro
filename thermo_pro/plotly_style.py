"""Plotly counterpart to :mod:`thermo_pro.style`.

The palette is *imported*, not duplicated -- one set of colours, two renderers.
Only the five matplotlib-specific helpers in ``style.py`` need equivalents here.

Two matplotlib conveniences have no Plotly analogue and are hand-rolled:

* ``layout="constrained"`` does not exist, so every margin is a constant below.
* ``legend_below``'s ``ncol`` is unsupported -- Plotly wraps horizontal legends
  on its own, so the column counts are simply dropped.
"""

import numpy as np
import plotly.graph_objects as go

from thermo_pro.style import (  # noqa: F401  (re-exported for the figure modules)
    AXIS,
    BAND_INNER,
    BAND_OUTER,
    COOL,
    GRID,
    INK,
    MUTED,
    RECENT,
    SEASONS,
    SECONDARY,
    SEQUENTIAL,
    SURFACE,
    WARM,
)

FONT = "system-ui, -apple-system, Segoe UI, sans-serif"

# Applied to every axis at figure level rather than left to the template, so a
# host that merges its own template cannot repaint the chrome.
AXIS_STYLE = dict(
    showgrid=True, gridcolor=GRID, gridwidth=1, griddash="solid",
    zeroline=False, showline=True, linecolor=AXIS, linewidth=1, mirror=False,
    ticks="outside", ticklen=4, tickcolor=AXIS,
    tickfont=dict(color=MUTED, size=11, family=FONT),
    title=dict(font=dict(color=SECONDARY, size=12, family=FONT)),
)

TEMPLATE = go.layout.Template(
    layout=go.Layout(
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        font=dict(family=FONT, size=12, color=SECONDARY),
        title=dict(font=dict(size=16, color=INK), x=0, xanchor="left", y=0.97, yanchor="top"),
        xaxis=dict(
            showgrid=True, gridcolor=GRID, gridwidth=1, griddash="solid",
            zeroline=False, showline=True, linecolor=AXIS, linewidth=1, mirror=False,
            ticks="outside", ticklen=4, tickcolor=AXIS, tickfont=dict(color=MUTED, size=11),
            title=dict(font=dict(color=SECONDARY, size=12)),
        ),
        yaxis=dict(
            showgrid=True, gridcolor=GRID, gridwidth=1, griddash="solid",
            zeroline=False, showline=True, linecolor=AXIS, linewidth=1, mirror=False,
            ticks="outside", ticklen=4, tickcolor=AXIS, tickfont=dict(color=MUTED, size=11),
            title=dict(font=dict(color=SECONDARY, size=12)),
        ),
        legend=dict(
            orientation="h", yanchor="top", y=-0.14, xanchor="left", x=0,
            bgcolor="rgba(0,0,0,0)", font=dict(color=SECONDARY, size=11),
        ),
        hoverlabel=dict(font=dict(family=FONT, size=12), bordercolor=AXIS),
        margin=dict(l=70, r=40, t=64, b=80),
        colorway=[COOL, WARM, RECENT, MUTED],
    )
)


def rgba(colour: str, alpha: float) -> str:
    """``#rrggbb`` plus an alpha, as Plotly needs a separate fill colour string."""
    h = colour.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"


def shades(base: str, n: int) -> list[str]:
    """``n`` ordered steps of one hue, light to full strength.

    The hex equivalent of ``figures._shades`` -- blending toward the surface keeps
    an ordered set ordered without reaching for new hues.
    """
    h = base.lstrip("#")
    rgb = [int(h[i : i + 2], 16) for i in (0, 2, 4)]
    return [
        "#%02x%02x%02x" % tuple(int(round(255 - (255 - c) * t)) for c in rgb)
        for t in np.linspace(0.55, 1.0, n)
    ]


def apply_layout(
    fig: go.Figure,
    title: str = "",
    subtitle: str = "",
    ylabel: str = "",
    xlabel: str = "",
    height: int = 460,
    unified_hover: bool = False,
    uirevision: str | None = None,
) -> go.Figure:
    """Title, subtitle, axis labels and the chrome every chart shares.

    ``uirevision`` preserves the viewer's zoom and pan across a rerun: Plotly
    keeps the current view whenever the value is unchanged. Pass something that
    tracks the *data* (source, year, measure) and ignores cosmetic controls, so
    nudging a smoothing slider does not throw away a zoom.
    """
    fig.update_layout(
        template=TEMPLATE,
        height=height,
        title=dict(text=title) if title else None,
        margin=dict(l=70, r=40, t=92 if subtitle else 64, b=80),
        hovermode="x unified" if unified_hover else "closest",
        # Makes one tooltip and one spikeline span stacked panels rather than
        # each row hovering independently.
        hoversubplots="axis" if unified_hover else None,
        uirevision=uirevision,
        # Set at figure level, not left to the template. Streamlit's front end
        # merges its own theme into a chart's template, which silently repainted
        # the surface and the tick labels; figure-level values outrank any
        # template, so these are the ones that actually survive.
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        font=dict(family=FONT, size=12, color=SECONDARY),
        legend=dict(
            orientation="h", yanchor="top", y=-0.14, xanchor="left", x=0,
            bgcolor="rgba(0,0,0,0)", font=dict(color=SECONDARY, size=11, family=FONT),
        ),
        title_font=dict(color=INK, size=16, family=FONT),
        hoverlabel=dict(bgcolor=SURFACE, bordercolor=AXIS,
                        font=dict(color=INK, size=12, family=FONT)),
    )
    # Same reasoning for the axis chrome: applies to every axis, subplots included.
    fig.update_xaxes(**AXIS_STYLE)
    fig.update_yaxes(**AXIS_STYLE)
    if subtitle:
        # Paper coordinates, just under the title -- the equivalent of the
        # axes-fraction annotation style_axes uses.
        fig.add_annotation(
            text=subtitle, xref="paper", yref="paper", x=0, y=1.045,
            xanchor="left", yanchor="bottom", showarrow=False,
            font=dict(color=MUTED, size=11),
        )
    # Single-panel charts have one axis, so these apply cleanly. Faceted charts
    # pass empty labels here and set their own per-axis.
    if ylabel:
        fig.update_yaxes(title_text=ylabel)
    if xlabel:
        fig.update_xaxes(title_text=xlabel)
    return fig


def _runs(mask) -> list[tuple[int, int]]:
    """``(start, stop)`` index pairs for each contiguous True span."""
    m = np.asarray(mask, dtype=bool)
    if not m.any():
        return []
    edges = np.diff(np.concatenate([[False], m, [False]]).astype(np.int8))
    return list(zip(np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)))


def masked_band(
    fig: go.Figure,
    x,
    lower,
    upper,
    mask,
    colour: str,
    name: str,
    opacity: float = 0.55,
    row: int | None = None,
    col: int | None = None,
    showlegend: bool = True,
) -> None:
    """``fill_between(x, lower, upper, where=mask)`` for Plotly.

    Each contiguous run of the mask becomes a closed ring -- along the upper edge,
    back down the lower. Runs are joined by ``None``, which Plotly reads as a
    subpath break, so one trace carries them all: one legend entry, and clicking
    it toggles the whole band.

    Like the matplotlib original (which does not pass ``interpolate=``), the edges
    clip bluntly at sample boundaries rather than at the true crossing point.
    """
    x = np.asarray(x)
    lower = np.asarray(lower, dtype=float)
    upper = np.asarray(upper, dtype=float)

    xs: list = []
    ys: list = []
    for start, stop in _runs(mask):
        span = slice(start, stop)
        xs += [*x[span], *x[span][::-1], None]
        ys += [*upper[span], *lower[span][::-1], None]

    fig.add_trace(
        go.Scatter(
            x=xs, y=ys, fill="toself", fillcolor=rgba(colour, opacity),
            line=dict(width=0), mode="lines", hoverinfo="skip",
            name=name, legendgroup=name, showlegend=showlegend,
        ),
        row=row, col=col,
    )


def band(
    fig: go.Figure,
    x,
    lower,
    upper,
    colour: str,
    name: str,
    opacity: float = 1.0,
    row: int | None = None,
    col: int | None = None,
    showlegend: bool = True,
) -> None:
    """An unconditional filled band between two curves."""
    x = np.asarray(x)
    xs = np.concatenate([x, x[::-1]])
    ys = np.concatenate([np.asarray(upper, dtype=float), np.asarray(lower, dtype=float)[::-1]])
    fig.add_trace(
        go.Scatter(
            x=xs, y=ys, fill="toself", fillcolor=rgba(colour, opacity),
            line=dict(width=0), mode="lines", hoverinfo="skip",
            name=name, legendgroup=name, showlegend=showlegend,
        ),
        row=row, col=col,
    )


def joined(segments: list[tuple]) -> tuple[list, list]:
    """Concatenate many (x, y) series into one None-separated pair.

    Lets a bundle of identically-styled lines ride on a single trace, which keeps
    the trace count down and makes the legend entry toggle the bundle as a unit.
    """
    xs: list = []
    ys: list = []
    for sx, sy in segments:
        xs += [*sx, None]
        ys += [*sy, None]
    return xs, ys


def proxy(fig: go.Figure, name: str, colour: str, width: float = 2.0, mode: str = "lines",
          size: float = 8, symbol: str = "circle") -> None:
    """An empty trace that exists only to put an entry in the legend.

    The matplotlib code does this with ``ax.plot([], [], label=...)``; shapes such
    as ``add_vrect`` never appear in a Plotly legend, so they need one too.
    """
    fig.add_trace(
        go.Scatter(
            x=[None], y=[None], mode=mode, name=name,
            line=dict(color=colour, width=width),
            marker=dict(color=colour, size=size, symbol=symbol),
            hoverinfo="skip", showlegend=True,
        )
    )


def month_axis(fig: go.Figure, calendar, row: int | None = None, col: int | None = None) -> None:
    """Jan-Dec ticks from the reference calendar, matching ``_month_axis``."""
    starts = [d for d in calendar if d.day == 1]
    fig.update_xaxes(
        tickmode="array", tickvals=starts, ticktext=[d.strftime("%b") for d in starts],
        range=[calendar[0], calendar[-1]], row=row, col=col,
    )


def hour_axis(fig: go.Figure, row: int | None = None, col: int | None = None) -> None:
    hours = list(range(0, 24, 3))
    fig.update_xaxes(
        tickmode="array", tickvals=hours, ticktext=[f"{h:02d}" for h in hours],
        row=row, col=col,
    )


def link_axes(fig: go.Figure, rows: int, cols: int) -> None:
    """Make every panel in a grid zoom together, in both dimensions.

    ``shared_xaxes=True`` on ``make_subplots`` only links down columns, which is
    not what ``sharex=True`` means in matplotlib.
    """
    for n in range(2, rows * cols + 1):
        fig.update_layout({f"xaxis{n}": dict(matches="x"), f"yaxis{n}": dict(matches="y")})
