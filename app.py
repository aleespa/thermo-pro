"""Streamlit dashboard.

    uv run streamlit run app.py     ->  http://localhost:8501

Backend is forced to Agg before anything imports pyplot: this process has no
display, and the figures are only ever rendered into the page.
"""

import matplotlib

matplotlib.use("Agg")

import streamlit as st  # noqa: E402

from thermo_pro.dashboard import climate_view, sensor_view  # noqa: E402

st.set_page_config(page_title="thermo-pro", page_icon="🌡️", layout="wide")

# url_path is required here: Streamlit infers it from the callable's name, and
# both views expose theirs as `render`, which collides.
st.navigation(
    [
        st.Page(climate_view.render, title="London climate", icon="🌡️",
                url_path="london", default=True),
        st.Page(sensor_view.render, title="Indoor sensor", icon="🏠",
                url_path="sensor"),
    ]
).run()
