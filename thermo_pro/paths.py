"""Project paths, resolved absolutely.

Everything here is anchored to this file's location rather than the working
directory, so the CLI and the dashboard both work no matter where they are
launched from.
"""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
CACHE_DIR = DATA_DIR / "cache"

# Exports from the ThermoPro Android app. Listed explicitly rather than globbed
# so nothing unexpected is ever loaded -- add a line after each new export.
# Note the literal space in the three "TP357S " filenames; it is on disk.
#
# ORDER IS LOAD-BEARING. The exports overlap heavily: 1,171,927 raw rows collapse
# to 575,215, so 596,712 timestamps appear in more than one file. read_multiple_files
# resolves them with keep="first", which means the winner depends on this order --
# and the files disagree on 142 readings. Sorting this list changes the data.
# Append new exports at the end; do not reorder.
SENSOR_FILES = [
    DATA_DIR / name
    for name in (
        "ThermoProSensor_export_TP357S _04092025.csv",
        "ThermoProSensor_export_TP357S _16102025.csv",
        "ThermoProSensor_export_TP357S _06032025.csv",
        "ThermoProSensor_export_Sala_05032026.csv",
        "TempProSensor_Export_Sala_01062026.csv",
        "TempProSensor_Export_Sala_09082026.csv",
    )
]
