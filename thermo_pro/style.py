"""Shared plot styling: one palette and one set of chrome for every figure.

Colour carries exactly one job per chart. Polarity uses the diverging
warm/cool pair; magnitude uses a single-hue blue ramp; everything that is
context rather than subject recedes to grey.
"""

import matplotlib.dates as mdates
import matplotlib.pyplot as plt

# The chart surface is pure white and the page behind it is a shade darker (see
# .streamlit/config.toml), so a figure reads as a distinct object on the page and
# the grey bands have something to sit against.
SURFACE = "#ffffff"
INK = "#0b0b0b"
SECONDARY = "#52514e"
MUTED = "#898781"
GRID = "#e1e0d9"
AXIS = "#c3c2b7"

WARM = "#e34948"  # diverging warm pole
COOL = "#2a78d6"  # diverging cool pole
# A lighter step of the same blue, for context series that must stay clearly
# blue without competing with COOL.
RECENT = "#5598e7"
BAND_OUTER = "#eceae4"
BAND_INNER = "#d8d7cf"

# Single-hue sequential ramp (blue 100 -> 700), for density and magnitude.
SEQUENTIAL = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]

# Four seasons are ordered, not nominal, so they take steps of one ramp rather
# than four unrelated hues -- and four categorical hues would fail the
# all-pairs colourblind check on a scatter anyway.
SEASONS = [
    ("Winter", (12, 1, 2), "#184f95"),
    ("Spring", (3, 4, 5), "#3987e5"),
    ("Summer", (6, 7, 8), "#e34948"),
    ("Autumn", (9, 10, 11), "#eb6834"),
]


def style_axes(ax, ylabel: str = "", title: str = "", subtitle: str = "", xlabel: str = "") -> None:
    """Recessive chrome: hairline solid grid, muted axes, no top/right spines."""
    ax.set_facecolor(SURFACE)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(AXIS)
    ax.spines[["left", "bottom"]].set_linewidth(0.8)
    ax.tick_params(colors=MUTED, labelsize=9, length=3, width=0.8)
    ax.grid(True, color=GRID, lw=0.7, ls="-", zorder=0)
    ax.set_axisbelow(True)
    if ylabel:
        ax.set_ylabel(ylabel, color=SECONDARY, fontsize=10)
    if xlabel:
        ax.set_xlabel(xlabel, color=SECONDARY, fontsize=10)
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


def legend_below(fig, ax, ncol: int) -> None:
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


def date_axis(ax) -> None:
    """Month ticks with the year shown only where it changes."""
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.ConciseDateFormatter(mdates.MonthLocator()))


def hour_axis(ax) -> None:
    ax.set_xlim(0, 23)
    ax.set_xticks(range(0, 24, 3))
    ax.set_xticklabels([f"{h:02d}" for h in range(0, 24, 3)])


def figure(**kwargs):
    """A constrained-layout figure on the shared surface colour."""
    kwargs.setdefault("facecolor", SURFACE)
    kwargs.setdefault("layout", "constrained")
    return plt.subplots(**kwargs)
