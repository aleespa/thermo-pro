"""Entry point.

    python main.py 2022                 how unusual was 2022 in London?
    python main.py 2022 --baseline 20   compare against 20 years instead of 30
    python main.py 2022 --source ncei   real station observations, not reanalysis
    python main.py 2022 --column tmin   overnight minima instead of daytime maxima
    python main.py --sensor             the original indoor ThermoPro plots
"""

import argparse
from pathlib import Path

import matplotlib.pyplot as plt

from thermo_pro import climate, climate_figures, figures
from thermo_pro.climate_sources import HEATHROW, load_daily

SENSOR_FILES = [
    Path("data/ThermoProSensor_export_TP357S _04092025.csv"),
    Path("data/ThermoProSensor_export_TP357S _16102025.csv"),
    Path("data/ThermoProSensor_export_TP357S _06032025.csv"),
    Path("data/ThermoProSensor_export_Sala_05032026.csv"),
    Path("data/TempProSensor_Export_Sala_01062026.csv"),
]


def climate_report(year: int, baseline: int, source: str, column: str, save: Path | None) -> None:
    df = load_daily(location=HEATHROW, source=source)
    period = climate.baseline_years(df, year, length=baseline)

    print()
    print(climate.format_summary(climate.summarise(df, year, period, column=column)))
    print()

    named_figures = {
        "ranking": climate_figures.plot_year_ranking(df, year, period, column),
        "cumulative": climate_figures.plot_cumulative_anomaly(df, year, period, column),
        "monthly": climate_figures.plot_monthly_anomaly(df, year, period, column),
        "daily": climate_figures.plot_year_vs_normal(df, year, period),
    }

    if save:
        save.mkdir(parents=True, exist_ok=True)
        for name, fig in named_figures.items():
            path = save / f"{year}_{column}_{name}.png"
            fig.savefig(path, dpi=150, bbox_inches="tight", facecolor=fig.get_facecolor())
            print(f"Saved {path}")

    plt.show()


def sensor_report() -> None:
    df = figures.read_multiple_files(SENSOR_FILES)
    figures.plot_daily_range(df, "Temperature_Celsius", "Temperature (°C)", "Rolling Temperature Range")
    figures.plot_daily_range(df, "Relative_Humidity(%)", "Relative Humidity (%)", "Rolling Humidity Range")
    figures.plot_diurnal_temperature(df)
    figures.plot_diurnal_temperature(df, "Relative_Humidity(%)")
    figures.plot_temp_humidity_scatter(df)
    plt.show()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("year", nargs="?", type=int, help="year to examine")
    parser.add_argument("--baseline", type=int, default=30, help="baseline length in years (default 30)")
    parser.add_argument("--source", choices=("open-meteo", "ncei"), default="open-meteo",
                        help="open-meteo = ERA5 reanalysis (default), ncei = GHCN station observations")
    parser.add_argument("--column", choices=("tmax", "tmin"), default="tmax",
                        help="daily maximum (default) or daily minimum")
    parser.add_argument("--save", type=Path, help="also write the figures as PNGs to this directory")
    parser.add_argument("--sensor", action="store_true", help="plot the indoor ThermoPro data instead")
    args = parser.parse_args()

    if args.sensor:
        sensor_report()
    elif args.year:
        climate_report(args.year, args.baseline, args.source, args.column, args.save)
    else:
        parser.error("give a year (e.g. `python main.py 2022`) or pass --sensor")


if __name__ == "__main__":
    main()
