"""Chart rendering for the dashboard.

On screen the charts are Plotly, so they can be hovered, zoomed and filtered by
clicking the legend. The download button still goes through matplotlib: those
figures are the ones the CLI writes, so a download matches ``main.py --save``
byte for byte, and Plotly's own static export would need ``kaleido`` -- a third
rendering of every chart, and a slow one.

The matplotlib path is *deferred*: ``st.download_button`` accepts a callable and
only invokes it when the user actually clicks, so viewing a chart never pays for
the image nobody asked for.
"""

import io
import threading
from collections.abc import Callable
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

# Matches main.py --save.
DPI = 150

CONFIG = {
    "displaylogo": False,
    # Deliberately off: with it on, scrolling the page while the pointer is over
    # a chart zooms the chart instead of scrolling. Box-zoom and the modebar
    # cover the same ground without hijacking the page.
    "scrollZoom": False,
    "doubleClick": "reset",
    "modeBarButtonsToRemove": ["select2d", "lasso2d", "autoScale2d"],
    # Client-side render, so no kaleido. scale is the dpi analogue.
    "toImageButtonOptions": {"format": "png", "scale": 2},
}


@st.cache_data(show_spinner=False, max_entries=32)
def _figure(_build: Callable[[], go.Figure], key: tuple) -> go.Figure:
    """Build a Plotly figure, cached on an explicit key.

    ``_build`` is underscore-prefixed so Streamlit leaves it out of the hash -- a
    closure has a fresh identity every rerun and would never hit. ``key`` must
    therefore name every value ``_build`` closes over.
    """
    return _build()


@st.cache_resource
def _draw_lock() -> threading.RLock:
    """pyplot's figure registry is process-global; two tabs exporting at once is
    a real race."""
    return threading.RLock()


@st.cache_data(show_spinner="Rendering PNG…", max_entries=16)
def _png(_build: Callable[[], Figure], key: tuple) -> bytes:
    """Build a matplotlib figure, encode it, close it. Only runs on a download click."""
    with _draw_lock():
        fig = _build()
        try:
            buffer = io.BytesIO()
            fig.savefig(buffer, format="png", dpi=DPI, bbox_inches="tight",
                        facecolor=fig.get_facecolor())
            return buffer.getvalue()
        finally:
            # close, not clf: clf empties the figure but leaves it registered.
            plt.close(fig)


def plotly_block(
    build: Callable[[], go.Figure],
    key: tuple,
    filename: str,
    png_build: Callable[[], Figure] | None = None,
) -> None:
    """Render an interactive chart, with an optional print-quality PNG download."""
    fig = _figure(build, key)

    config = dict(CONFIG)
    config["toImageButtonOptions"] = {**CONFIG["toImageButtonOptions"],
                                      "filename": Path(filename).stem}
    # theme=None matters: st.plotly_chart defaults to theme="streamlit", which
    # overlays Streamlit's own colorway and layout on top of our template.
    st.plotly_chart(fig, width="stretch", theme=None, config=config, key=f"chart-{filename}")

    if png_build is not None:
        st.download_button(
            "Download PNG",
            data=lambda: _png(png_build, key),
            file_name=filename,
            mime="image/png",
            key=f"download-{filename}",
        )
