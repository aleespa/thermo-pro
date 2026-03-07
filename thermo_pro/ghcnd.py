import requests
import pandas as pd
from pathlib import Path

BASE_URL = "https://www.ncei.noaa.gov/pub/data/ghcn/daily/"


def download_station_inventory(output_dir="data"):
    """Download and parse GHCN station inventory."""
    Path(output_dir).mkdir(exist_ok=True)
    inventory_path = Path(output_dir) / "ghcnd-stations.txt"

    if not inventory_path.exists():
        print("Downloading station inventory...")
        url = BASE_URL + "ghcnd-stations.txt"
        response = requests.get(url)
        response.raise_for_status()
        with open(inventory_path, "wb") as f:
            f.write(response.content)
        print("Station inventory downloaded.")

    cols = [
        ("id", 0, 11),
        ("latitude", 12, 20),
        ("longitude", 21, 30),
        ("elevation", 31, 37),
        ("state", 38, 40),
        ("name", 41, 71),
        ("gsn_flag", 72, 75),
        ("hcn_flag", 76, 79),
        ("wmo_id", 80, 85),
    ]
    df = pd.DataFrame([
        {name: line[start:end].strip() for name, start, end in cols}
        for line in open(inventory_path, encoding="utf-8").read().splitlines()
    ])
    return df


def filter_uk_stations(df):
    """Filter stations located in the UK (approx lat/lon)."""
    # Rough bounding box for UK
    lat_min, lat_max = 49.8, 60.9
    lon_min, lon_max = -8.6, 1.8
    df = df.astype({"latitude": float, "longitude": float})
    mask = (
            (df["latitude"] >= lat_min)
            & (df["latitude"] <= lat_max)
            & (df["longitude"] >= lon_min)
            & (df["longitude"] <= lon_max)
    )
    return df[mask].reset_index(drop=True)


def download_station_data(station_id, output_dir="data"):
    """Download a specific station’s daily data."""
    Path(output_dir).mkdir(exist_ok=True)
    url = f"{BASE_URL}all/{station_id}.dly"
    filepath = Path(output_dir) / f"{station_id}.dly"

    print(f"Downloading data for {station_id} ...")
    r = requests.get(url)
    if r.status_code != 200:
        raise ValueError(f"Station {station_id} not found at NOAA.")
    with open(filepath, "wb") as f:
        f.write(r.content)
    print(f"Saved {filepath}")
    return filepath


def parse_dly(filepath, start_date=None, end_date=None):
    """Parse a .dly file into a Pandas DataFrame, optionally filtering by date."""
    rows = []
    with open(filepath, "r") as f:
        for line in f:
            station_id = line[0:11]
            year = int(line[11:15])
            month = int(line[15:17])
            element = line[17:21]

            for i in range(31):
                value = line[21 + i * 8:26 + i * 8].strip()
                if value == "-9999" or not value:
                    continue
                day = i + 1
                try:
                    value = int(value) / 10.0  # NOAA stores tenths of °C
                except ValueError:
                    continue
                date = pd.Timestamp(year=year, month=month, day=day)
                rows.append((station_id, date, element, value))

    df = pd.DataFrame(rows, columns=["station", "date", "element", "value"])
    df = df.pivot(index="date", columns="element", values="value").reset_index()
    df = df.sort_values("date")

    # ✅ Apply date filters if provided
    if start_date:
        df = df[df["date"] >= pd.Timestamp(start_date)]
    if end_date:
        df = df[df["date"] <= pd.Timestamp(end_date)]

    return df
