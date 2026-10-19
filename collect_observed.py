"""
CHEG 807 Part A - pull what actually happened (hourly precipitation) in Ambon
over the past N completed days. Python port of ambon_observed.m.

Saves:
  data/observed_snapshots/ambon_observed_<pull stamp>.csv - this pull, untouched
  data/ambon_observed_all.csv - merged master; newest pull wins per hour

Rain = 1 if Precip_mm >= 0.1 mm in that hour. ValidEndWIT = END of the hour.
Env var DAYS sets N (default 14).
"""
import csv
import json
import os
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

LAT, LON = -3.6954, 128.1814
SITE_TZ = ZoneInfo("Asia/Jayapura")
RAIN_THR = 0.1
FMT = "%Y-%m-%d %H:%M"
COLS = ["ValidEndWIT", "Precip_mm", "Rain", "PulledUTC"]
OUT = Path(__file__).resolve().parent / "data"


def main():
    n_days = int(os.environ.get("DAYS", "14") or 14)
    today_site = datetime.now(SITE_TZ).date()
    end = today_site - timedelta(days=1)          # completed days only
    start = end - timedelta(days=n_days - 1)

    params = urllib.parse.urlencode({
        "latitude": LAT, "longitude": LON,
        "start_date": start.isoformat(), "end_date": end.isoformat(),
        "hourly": "precipitation", "timezone": "Asia/Jayapura",
    })
    with urllib.request.urlopen(f"https://api.open-meteo.com/v1/forecast?{params}",
                                timeout=30) as r:
        h = json.loads(r.read().decode("utf-8"))["hourly"]

    pulled = datetime.now(timezone.utc).strftime(FMT)
    rows = []
    for ts, p in zip(h["time"], h["precipitation"]):
        t = datetime.strptime(ts, "%Y-%m-%dT%H:%M").strftime(FMT)
        rows.append({"ValidEndWIT": t,
                     "Precip_mm": "" if p is None else f"{p:g}",
                     "Rain": "" if p is None else int(p >= RAIN_THR),
                     "PulledUTC": pulled})

    snap_dir = OUT / "observed_snapshots"
    snap_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%MZ")
    write(snap_dir / f"ambon_observed_{stamp}.csv", rows)

    master = OUT / "ambon_observed_all.csv"
    merged = {}
    if master.exists():
        with open(master, newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                merged[row["ValidEndWIT"]] = row
    for row in rows:                                  # newest pull wins
        merged[row["ValidEndWIT"]] = row
    write(master, [merged[k] for k in sorted(merged)])

    rainy = sum(1 for r in rows if r["Rain"] == 1)
    print(f"Pulled {start} to {end} ({len(rows)} hours, {rainy} rainy). "
          f"Master now {len(merged)} hours.")


def write(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
