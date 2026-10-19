"""
CHEG 807 Part A - daily capture of the 48-h hourly rain forecast for
Ambon, Indonesia. Python port of ambon_forecast_log.m, run by GitHub Actions.

Source: Open-Meteo Forecast API (https://open-meteo.com), "best match" blend.

Each successful capture APPENDS to (same columns as the MATLAB version):
  data/ambon_forecast_all.csv   - all 48 forecast hours from this run
  data/ambon_forecast_day1.csv  - lead hours  1-24
  data/ambon_forecast_day2.csv  - lead hours 25-48
and saves:
  data/raw_json/forecast_<UTC stamp>.json - untouched API response
  data/run_log.txt                         - one line per run / skip / failure

TIME CONVENTION: hourly values are labelled by the END of the hour
(ValidEndWIT = 14:00 means 13:00-14:00 Ambon time, WIT = UTC+9).

Modes (env var MODE):
  scheduled (default) - only captures if it is 7:30-8:30 am New York time
                        AND no in-window capture exists yet for today.
                        Several scheduled attempts per morning are safe.
  test                - captures now, but writes to test_runs/ only
                        (never touches the real data files).
  capture             - captures now into the real files (emergency
                        manual run); rows are flagged InWindow 0/1 honestly.
"""
import csv
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, time as dtime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

LAT, LON = -3.6954, 128.1814
SITE_TZ = ZoneInfo("Asia/Jayapura")      # WIT, UTC+9, no DST
MY_TZ = ZoneInfo("America/New_York")     # collection clock (handles DST)
WIN_START, WIN_END = dtime(7, 30), dtime(8, 30)
URL = "https://api.open-meteo.com/v1/forecast"
FMT = "%Y-%m-%d %H:%M"
COLS = ["IssueUTC", "IssueET", "InWindow", "ValidEndWIT", "LeadHr",
        "LeadDay", "RainChance_pct", "Precip_mm", "Temp_C"]

ROOT = Path(__file__).resolve().parent


def num(x):
    """Format a number like MATLAB's writetable (no trailing .0); blank if null."""
    if x is None:
        return ""
    return f"{x:g}" if isinstance(x, float) else str(x)


def log(out_dir: Path, msg: str):
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")
    with open(out_dir / "run_log.txt", "a", encoding="utf-8") as f:
        f.write(f"{stamp}  {msg}\n")
    print(msg)


def already_captured_today(out_dir: Path, today_et: str) -> bool:
    f = out_dir / "ambon_forecast_day1.csv"
    if not f.exists():
        return False
    with open(f, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row["IssueET"].startswith(today_et) and row["InWindow"].strip() == "1":
                return True
    return False


def fetch() -> str:
    params = urllib.parse.urlencode({
        "latitude": LAT, "longitude": LON, "forecast_days": 3,
        "hourly": "precipitation_probability,precipitation,temperature_2m",
        "timezone": "Asia/Jayapura",
    })
    last_err = None
    for attempt in range(1, 4):
        try:
            with urllib.request.urlopen(f"{URL}?{params}", timeout=30) as r:
                return r.read().decode("utf-8")
        except Exception as e:  # noqa: BLE001
            last_err = e
            print(f"fetch attempt {attempt} failed: {e}")
            if attempt < 3:
                time.sleep(30)
    raise RuntimeError(f"Could not reach Open-Meteo after 3 attempts: {last_err}")


def build_rows(raw: str, run_utc: datetime, in_window: bool):
    run_et = run_utc.astimezone(MY_TZ)
    run_site = run_utc.astimezone(SITE_TZ)
    issue_hour = run_site.replace(minute=0, second=0, microsecond=0)
    h = json.loads(raw)["hourly"]
    rows = []
    for i, ts in enumerate(h["time"]):
        t = datetime.strptime(ts, "%Y-%m-%dT%H:%M").replace(tzinfo=SITE_TZ)
        lead = round((t - issue_hour).total_seconds() / 3600)
        if 1 <= lead <= 48:
            rows.append({
                "IssueUTC": run_utc.strftime(FMT),
                "IssueET": run_et.strftime(FMT),
                "InWindow": 1 if in_window else 0,
                "ValidEndWIT": t.strftime(FMT),
                "LeadHr": lead,
                "LeadDay": (lead + 23) // 24,
                "RainChance_pct": num(h["precipitation_probability"][i]),
                "Precip_mm": num(h["precipitation"][i]),
                "Temp_C": num(h["temperature_2m"][i]),
            })
    return rows, run_et, run_site


def append_csv(path: Path, rows):
    new = not path.exists()
    with open(path, "a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS, lineterminator="\n")
        if new:
            w.writeheader()
        w.writerows(rows)


def main():
    mode = os.environ.get("MODE", "scheduled").strip().lower()
    run_utc = datetime.now(timezone.utc)
    run_et = run_utc.astimezone(MY_TZ)
    in_window = WIN_START <= run_et.time() <= WIN_END
    out_dir = ROOT / ("test_runs" if mode == "test" else "data")

    if mode == "scheduled":
        if not in_window:
            print(f"{run_et:%Y-%m-%d %H:%M} ET is outside 7:30-8:30; nothing to do.")
            return
        if already_captured_today(out_dir, run_et.strftime("%Y-%m-%d")):
            print("Today's in-window capture already exists; nothing to do.")
            return

    try:
        raw = fetch()
    except RuntimeError as e:
        log(out_dir, f"RUN_FAILED ({mode}) {e}")
        sys.exit(1)

    raw_dir = out_dir / "raw_json"
    raw_dir.mkdir(parents=True, exist_ok=True)
    (raw_dir / f"forecast_{run_utc:%Y%m%dT%H%MZ}.json").write_text(raw, encoding="utf-8")

    rows, run_et, run_site = build_rows(raw, run_utc, in_window)
    append_csv(out_dir / "ambon_forecast_all.csv", rows)
    append_csv(out_dir / "ambon_forecast_day1.csv", [r for r in rows if r["LeadDay"] == 1])
    append_csv(out_dir / "ambon_forecast_day2.csv", [r for r in rows if r["LeadDay"] == 2])

    log(out_dir, f"OK issued {run_et:%Y-%m-%d %H:%M} ET ({run_site:%Y-%m-%d %H:%M} WIT), "
                 f"{len(rows)} hours saved, in window: {int(in_window)}"
                 + ("" if mode == "scheduled" else f" [{mode}]"))


if __name__ == "__main__":
    main()
