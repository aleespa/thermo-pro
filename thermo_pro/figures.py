from thermo_pro.data import read_multiple_files

import matplotlib.pyplot as plt
import pandas as pd
from pathlib import Path
import matplotlib.cm as cm
import matplotlib.colors as mcolors


def plot_temp_humidity_scatter(df, temp_col="Temperature_Celsius", hum_col="Relative_Humidity(%)", cmap="viridis"):
    df = df.copy()
    df[temp_col] = pd.to_numeric(df[temp_col], errors="coerce")
    df[hum_col] = pd.to_numeric(df[hum_col], errors="coerce")

    # Drop rows with NaN
    df = df.dropna(subset=[temp_col, hum_col])

    # Extract DayOfYear for coloring
    df["DayOfYear"] = df.index.dayofyear

    # Normalize colormap
    norm = mcolors.Normalize(vmin=df["DayOfYear"].min(),
                             vmax=df["DayOfYear"].max())
    sm = cm.ScalarMappable(cmap=cmap, norm=norm)

    # Plot
    fig, ax = plt.subplots(figsize=(7, 6))
    sc = ax.scatter(df[temp_col], df[hum_col],
                    c=df["DayOfYear"], cmap=cmap, norm=norm,
                    alpha=0.1, edgecolor="none", s=20,zorder=2)

    ax.set_xlabel("Temperature (°C)")
    ax.set_ylabel("Relative Humidity (%)")
    ax.set_title("Temperature vs Humidity (Colored by Day of Year)")
    ax.spines[['top', 'right']].set_visible(False)
    ax.grid(True, alpha=0.5, ls="--", zorder=1)

    # Add colorbar
    cbar = fig.colorbar(sm, ax=ax, orientation="vertical", label="Day of Year")

def plot_diurnal_temperature(df, column="Temperature_Celsius", cmap="viridis"):
    df = df.copy()
    df[column] = pd.to_numeric(df[column], errors="coerce")

    # Extract hour & month info
    df["Hour"] = df.index.hour
    df["Month"] = df.index.month

    # Group by Month & Hour → average per hour per month
    monthly_hourly = df.groupby(["Month", "Hour"])[column].mean().reset_index()

    # Assign each month a color drawn from its season's colormap
    # Sample at 0.3, 0.55, 0.8 to avoid very dark/light extremes
    season_cmaps = {
        "winter": [12, 1, 2],
        "spring": [3, 4, 5],
        "summer": [6, 7, 8],
        "autumn": [9, 10, 11],
    }
    sample_points = [0.3, 0.55, 0.8]

    month_colors = {}
    for season, months in season_cmaps.items():
        cmap_obj = cm.get_cmap(season)
        for month, t in zip(months, sample_points):
            month_colors[month] = cmap_obj(t)

    month_names = [
        "Jan", "Feb", "Mar", "Apr", "May", "Jun",
        "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"
    ]

    # Plot
    fig, ax = plt.subplots(figsize=(10, 5))

    for month, group in monthly_hourly.groupby("Month"):
        ax.plot(
            group["Hour"], group[column],
            color=month_colors[month],
            lw=2,
            label=month_names[month - 1]
        )

    ax.set_xlim(0, 23)
    ax.set_xlabel("Hour of Day")
    ax.set_ylabel("Temperature (°C)")
    ax.set_title("Monthly Mean Diurnal Temperature Profiles")
    ax.grid(True, alpha=0.5, ls="--")
    ax.spines[['top', 'right']].set_visible(False)
    ax.legend(title="Month", bbox_to_anchor=(1.02, 1), loc="upper left")

    plt.tight_layout()
    plt.show()

def plot_daily_range(df, column, ylabel, title, window=2, color_fill="grey"):
    df = df.copy()
    df[column] = pd.to_numeric(df[column], errors="coerce")

    # Daily resample
    daily = df[column].resample("D")
    daily_max = daily.max()
    daily_min = daily.min()
    daily_mean = daily.mean()

    # Rolling statistics
    roll_max = daily_max.rolling(window=window, min_periods=1).max()
    roll_min = daily_min.rolling(window=window, min_periods=1).min()
    roll_mean = daily_mean.rolling(window=window, min_periods=1).mean()  # optional trend line

    # Plot
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.fill_between(roll_max.index, roll_min, roll_max,
                    color=color_fill, alpha=0.3,
                    label=f"{window}-Day Rolling Min–Max", lw=0)
    ax.plot(roll_mean.index, roll_mean,
            color="red", lw=2, label=f"{window}-Day Rolling Mean",
            solid_capstyle='round', solid_joinstyle='round')

    ax.set_xlabel("Date")
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.legend()
    ax.spines[['top', 'right']].set_visible(False)
    ax.grid(True, alpha=0.5, ls="--")


def main():
    df = read_multiple_files([
        Path("data/ThermoProSensor_export_TP357S _04092025.csv"),
        Path("data/ThermoProSensor_export_TP357S _16102025.csv"),
        Path("data/ThermoProSensor_export_TP357S _06032025.csv"),
        Path("data/ThermoProSensor_export_Sala_05032026.csv"),
        Path("data/TempProSensor_Export_Sala_01062026.csv")
    ])

    plot_daily_range(df, "Temperature_Celsius", "Temperature (°C)", "Rolling Temperature Range")
    plot_daily_range(df, "Relative_Humidity(%)", "Relative Humidity (%)", "Rolling Humidity Range")
    plot_diurnal_temperature(df)
    plot_diurnal_temperature(df,"Relative_Humidity(%)")
    plot_temp_humidity_scatter(df)
    plt.show()
