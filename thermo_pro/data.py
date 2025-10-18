from pathlib import Path

import pandas as pd


def read_single_file(path: Path):
    return (
        pd.read_csv(path, index_col=False, skiprows=1)
        .rename(columns=lambda c: c.strip().replace('\ufeff', ''))
        .assign(
            Date=lambda df: df["Date"].astype(str).str.strip().str.replace("\ufeff", "", regex=False),
            Time=lambda df: df["Time"].astype(str).str.strip().str.replace("\ufeff", "", regex=False),
            Datetime=lambda df: pd.to_datetime(
                df["Date"] + " " + df["Time"], format="%d/%m/%Y %H:%M"
            )
        )
        .set_index("Datetime")
    )

def read_multiple_files(paths: list[Path]):
    dfs = [read_single_file(p) for p in paths]
    df = pd.concat(dfs)
    # Remove duplicate timestamps and sort
    df = df[~df.index.duplicated(keep="first")].sort_index()
    return df