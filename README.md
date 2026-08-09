# thermo-pro

Indoor ThermoPro sensor logs, plus London outdoor climate for context.

## How unusual was a given year?

```bash
uv run python main.py 2022                 # 2022 vs the previous 30 years
uv run python main.py 2022 --baseline 20   # vs the previous 20 years instead
uv run python main.py 2022 --column tmin   # overnight minima instead of daytime maxima
uv run python main.py 2022 --source ncei   # real station observations, not reanalysis
uv run python main.py 2022 --save out      # also write PNGs
```

Prints a summary and draws four figures, coarse to fine:

| Figure | Question it answers |
|---|---|
| `ranking` | Where does the year sit among every year on record? |
| `cumulative` | How did the departure from normal accumulate month by month? |
| `monthly` | Which months were unusual, against the spread of baseline years? |
| `daily` | Day by day, when did the year leave the normal envelope? |

The indoor sensor plots are still there: `uv run python main.py --sensor`.

## Where the outdoor data comes from

Two providers, both free and key-less. Responses are cached under `data/cache/`,
so only the first run needs a network.

**`open-meteo`** (default) — ERA5 reanalysis via the Open-Meteo archive API.
1940 to two days ago, no gaps, works at any lat/lon. It is a ~9–25 km grid cell
rather than a thermometer, so it is smoother than real observations and clips
local extremes.

**`ncei`** — GHCN-Daily station observations from NOAA's Access Data Service,
station `UKE00107650` (Heathrow, 1959 onwards). Genuine instrument readings, but
with gaps and a few months of lag.

Using both is the point: where they agree, the comparison against the indoor
sensor is trustworthy.

> Note: `UK000056225`, which appeared in earlier scripts here labelled as
> Heathrow, is **Oxford** — about 90 km northwest of London.

Other sources considered, if more rigour is ever needed:
[MIDAS Open](https://catalogue.ceda.ac.uk/uuid/9244f715ecfd4e74b0b6200de55e1b1a/)
(the Met Office's own archive, needs a free CEDA account),
[HadCET](https://www.metoffice.gov.uk/hadobs/hadcet/data/download.html) (daily
max/min for Central England back to 1878 — a region, not London, but by far the
longest daily record), and [Meteostat](https://dev.meteostat.net/).

## Method

For each of the 365 calendar days, a *climatology* is built from the baseline
period: the mean and the 10th/25th/50th/75th/90th percentiles. Percentiles pool a
±7 day window, so each day draws on ~30 years × 15 days of samples rather than 30
— without that the bands are noisy enough to read as signal.

The baseline defaults to the 30 complete years immediately before the selected
year, so a year is never scored against a baseline that includes itself.
February 29 is dropped so every year shares a 365-day axis.

If the selected year is still running, every baseline year is cut to the same
calendar days before the annual means are compared. Otherwise a year ending in
August would be judged on its summer alone and look far warmer than it is.
