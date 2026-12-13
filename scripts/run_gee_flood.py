"""Start Sentinel-1 flood-mask exports from Google Earth Engine to Google Drive.

Example:
    python scripts/run_gee_flood.py --project my-gee-project \
        --events research/flood_events.csv --ref-years 2024 2025 2026

flood_events.csv columns: name,start,end,orbit,pass,source
(dates YYYY-MM-DD, end exclusive; orbit = Sentinel-1 relative orbit number of the flood scene)
"""
import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from urbanshield.config import load_config
from urbanshield.geospatial.gee_flood import run_inventory


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True, help="Google Earth Engine cloud project id")
    ap.add_argument("--events", required=True, help="CSV with name,start,end,orbit")
    ap.add_argument("--ref-years", nargs="+", type=int, required=True)
    a = ap.parse_args()
    cfg = load_config()
    with open(a.events, newline="", encoding="utf-8") as fh:
        events = list(csv.DictReader(fh))
    if not events:
        sys.exit("No events in CSV — add documented flood windows first.")
    tasks = run_inventory(a.project, cfg["study_area"]["bbox"], events, a.ref_years)
    print(f"Started {len(tasks)} export task(s). Monitor them at https://code.earthengine.google.com/tasks")


if __name__ == "__main__":
    main()
