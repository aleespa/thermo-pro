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

    # Extract hour & date info
    df["Hour"] = df.index.hour
    df["Date"] = df.index.date
    df["DayOfYear"] = df.index.dayofyear

    # Group by Date & Hour → average per hour per day
    daily_hourly = df.groupby(["Date", "DayOfYear", "Hour"])[column].mean().reset_index()

    # Normalize colormap to days of year
    norm = mcolors.Normalize(vmin=daily_hourly["DayOfYear"].min(),
                             vmax=daily_hourly["DayOfYear"].max())
    sm = cm.ScalarMappable(cmap=cmap, norm=norm)

    # Plot
    fig, ax = plt.subplots(figsize=(10, 5))

    for day, group in daily_hourly.groupby("DayOfYear"):
        ax.plot(group["Hour"], group[column],
                color=sm.to_rgba(day), alpha=0.55, lw=1)

    # Mean profile in bold black
    mean_profile = daily_hourly.groupby("Hour")[column].mean()
    ax.plot(mean_profile.index, mean_profile, color="black", lw=2, label="Mean Profile")

    ax.set_xlim(0, 23)
    ax.set_xlabel("Hour of Day")
    ax.set_ylabel("Temperature (°C)")
    ax.set_title("Daily Temperature Profiles (Colored by Day of Year)")
    ax.grid(True, alpha=0.5, ls="--")
    ax.spines[['top', 'right']].set_visible(False)
    ax.legend()

    # Add colorbar
    cbar = fig.colorbar(sm, ax=ax, orientation="vertical", label="Day of Year")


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
    ])

    plot_daily_range(df, "Temperature_Celsius", "Temperature (°C)", "Rolling Temperature Range")
    plot_daily_range(df, "Relative_Humidity(%)", "Relative Humidity (%)", "Rolling Humidity Range")
    plot_diurnal_temperature(df)
    plot_diurnal_temperature(df,"Relative_Humidity(%)")
    plot_temp_humidity_scatter(df)
    plt.show()
