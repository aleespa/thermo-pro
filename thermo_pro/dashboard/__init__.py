"""Streamlit front end for the thermo-pro figures.

The plot functions in :mod:`thermo_pro.figures` and
:mod:`thermo_pro.climate_figures` are used unchanged -- they already return a
matplotlib ``Figure``. Everything here is about feeding them widget values and
not recomputing the expensive inputs on every rerun.
"""
