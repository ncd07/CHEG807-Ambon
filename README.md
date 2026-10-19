# CHEG 807 Part A — Ambon rain-forecast collection (cloud)

GitHub Actions runs the collection on GitHub's servers, so no personal computer needs to be on.

- **Site:** Ambon, Indonesia (−3.6954, 128.1814), WIT = UTC+9
- **Source:** Open-Meteo Forecast API (open-meteo.com), "best match" blend

## What runs automatically

| Workflow | When | Does |
|---|---|---|
| Daily Ambon forecast | 7:35 / 7:50 / 8:05 / 8:20 am ET (UTC times are set so this holds before and after the Nov 1 clock change) | Saves the next-48-h hourly rain chance. Stops after the first success each morning. |
| Weekly Ambon observed rain | Mondays ~10–11 am ET | Pulls the last 14 days of actual hourly rain and merges it into `data/ambon_observed_all.csv` |

## Data files (`data/`)

Same columns as the MATLAB version, so the same analysis code works.

- `ambon_forecast_day1.csv`, `ambon_forecast_day2.csv`, `ambon_forecast_all.csv`: IssueUTC, IssueET, InWindow, ValidEndWIT, LeadHr, LeadDay, RainChance_pct, Precip_mm, Temp_C
- `ambon_observed_all.csv`: ValidEndWIT, Precip_mm, Rain (≥ 0.1 mm), PulledUTC
- `raw_json/`: the untouched response from each capture (audit trail)
- `run_log.txt`: one line per capture or failure
- Captures made in MATLAB before the move to GitHub (Oct 17 and 18) were uploaded unchanged.

**Analysis rule:** use only rows with `InWindow = 1`.

## Manual runs (Actions tab → workflow → Run workflow)

- **test**: tries a capture but writes only to `test_runs/`. The real data is never touched.
- **capture**: an emergency real capture. Rows are flagged InWindow 1 or 0 depending on the actual time.

## Download the data for analysis

Go to **Code → Download ZIP**, or open a CSV and click **Download raw file**.
