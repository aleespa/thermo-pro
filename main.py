import numpy as np

from thermo_pro import figures


figures.main()

#
# from thermo_pro.ghcnd import (
#     download_station_inventory,
#     filter_uk_stations,
#     download_station_data,
#     parse_dly,
# )
# import matplotlib.pyplot as plt
# import pandas as pd
# import numpy as np
#
# # Step 1: Load UK stations
# stations = download_station_inventory()
# uk_stations = filter_uk_stations(stations)
# print(f"Found {len(uk_stations)} UK stations.")
# print(uk_stations.head(10)[["id", "name", "latitude", "longitude"]])
#
# # Step 2: Choose one station (e.g., Heathrow)
# station_id = "UK000056225"  # London Heathrow
#
# # Step 3: Download and parse data (2019–2025)
# filepath = download_station_data(station_id)
# df = parse_dly(filepath, start_date="2021-01-01", end_date="2025-12-31")
#
# # Step 4: Compute helper columns
# df["year"] = df["date"].dt.year
# df["month_day"] = df["date"].dt.strftime("%m-%d")  # MM-DD string for alignment
# df["month"] = df["date"].dt.month
# df["day"] = df["date"].dt.day
#
# # Step 5: Create a normalized date index for Jan–Dec
# # (We’ll use one "dummy" year to plot all years on the same timeline)
# df["plot_date"] = pd.to_datetime("2020-" + df["month_day"], format="%Y-%m-%d", errors="coerce")
#
# # Step 6: Plot TMAX and TMIN for each year
# plt.figure(figsize=(12, 6))
# years = list(range(2019, 2026))
# colors = plt.cm.plasma(np.linspace(0, 1, len(years)))  # distinct, bright colors
#
# for color, year in zip(colors, years):
#     subset = df[df["year"] == year]
#     if subset.empty:
#         continue
#     plt.plot(subset["plot_date"], subset["TMIN"], color=color, linewidth=1.2, label=f"{year} TMIN")
#
# # Step 7: Format the x-axis as months (Jan → Dec)
# plt.xticks(
#     pd.to_datetime(
#         ["2020-01-01", "2020-02-01", "2020-03-01", "2020-04-01",
#          "2020-05-01", "2020-06-01", "2020-07-01", "2020-08-01",
#          "2020-09-01", "2020-10-01", "2020-11-01", "2020-12-01"]
#     ),
#     ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
# )
#
# plt.title("Daily Maximum and Minimum Temperatures – London Heathrow (2019–2025)")
# plt.xlabel("Month")
# plt.ylabel("Temperature (°C)")
# plt.legend(title="Year & Metric", loc="upper right", ncol=2, fontsize=8)
# plt.grid(True, linestyle="--", alpha=0.4)
# plt.tight_layout()
# plt.show()