"""Figures in, PNG bytes out.

No ``Figure`` escapes this module. Streamlit re-runs the script on every
interaction, and matplotlib registers each new figure in a process-global
registry -- anything that leaks accumulates until it warns at twenty open.

Encoding is cached on an explicit key, so a rerun that changes nothing costs a
dict lookup rather than a rebuild plus an encode. The download button reuses
exactly the bytes already on screen instead of rendering a second time.
"""

import io
import threading
from collections.abc import Callable

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import streamlit as st  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

# Matches main.py --save, so a download from the browser is the same file the
# CLI would have written.
DPI = 150


@st.cache_resource
def _draw_lock() -> threading.RLock:
    """pyplot's figure registry is process-global; two browser tabs drawing at
    once is a real race."""
    return threading.RLock()


@st.cache_data(show_spinner=False, max_entries=64)
def _png(_build: Callable[[], Figure], key: tuple, dpi: int) -> bytes:
    """Build, encode, close.

    ``_build`` is underscore-prefixed so Streamlit leaves it out of the hash: a
    closure gets a fresh identity every rerun and would never hit. ``key`` is
    the real cache key, so it must name every value ``_build`` closes over. On
    a hit ``_build`` is never called at all.
    """
    with _draw_lock():
        fig = _build()
        try:
            buffer = io.BytesIO()
            fig.savefig(buffer, format="png", dpi=dpi, bbox_inches="tight",
                        facecolor=fig.get_facecolor())
            return buffer.getvalue()
        finally:
            # close, not clf: clf empties the figure but leaves it registered.
            plt.close(fig)


def figure_block(build: Callable[[], Figure], key: tuple, filename: str) -> None:
    """Render a figure and offer it as a download."""
    data = _png(build, key, DPI)
    st.image(data, width="stretch")
    st.download_button(
        "Download PNG",
        data=data,
        file_name=filename,
        mime="image/png",
        key=f"download-{filename}",
    )
