from pathlib import Path

import pandas as pd

TEMP = "Temperature_Celsius"
HUMIDITY = "Relative_Humidity(%)"
NUMERIC = (TEMP, HUMIDITY)


def read_single_file(path: Path):
    """Read one ThermoPro export into a datetime-indexed frame.

    The exports carry a BOM, a preamble line above the header, and a trailing
    empty column from the stray comma at the end of each row.
    """
    df = (
        # low_memory=False: the reading columns are coerced below anyway, and
        # chunked inference otherwise warns about mixed types on every file.
        pd.read_csv(path, index_col=False, skiprows=1, low_memory=False)
        .rename(columns=lambda c: c.strip().replace("﻿", ""))
        .assign(
            Date=lambda d: d["Date"].astype(str).str.strip().str.replace("﻿", "", regex=False),
            Time=lambda d: d["Time"].astype(str).str.strip().str.replace("﻿", "", regex=False),
            Datetime=lambda d: pd.to_datetime(
                d["Date"] + " " + d["Time"], format="%d/%m/%Y %H:%M"
            ),
        )
        .set_index("Datetime")
    )

    # Readings arrive as text -- a stray non-numeric row would otherwise poison
    # the whole column to object dtype and silently break every aggregation.
    for column in NUMERIC:
        if column in df:
            df[column] = pd.to_numeric(df[column], errors="coerce")

    return df.drop(columns=[c for c in df.columns if c.startswith("Unnamed")])


def read_multiple_files(paths: list[Path]):
    dfs = [read_single_file(p) for p in paths]
    df = pd.concat(dfs)
    # Remove duplicate timestamps and sort
    df = df[~df.index.duplicated(keep="first")].sort_index()
    return df
