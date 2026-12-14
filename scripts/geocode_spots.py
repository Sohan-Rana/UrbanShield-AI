"""Geocode the news-reported waterlogging spots with OpenStreetMap Nominatim.

Input : research/waterlogging_spots.csv      (place names copied from named news reports)
Output: research/waterlogging_spots_geocoded.csv
Cache : data/interim/geocode_cache.json       (so re-runs do not hit the server again)
Manual: research/spot_overrides.csv (optional) columns spot_id,lat,lon,note  -> wins over geocoding

Rules (please keep them, they make the result defensible in a paper):
  * If the main query finds nothing, the optional 'alt_query' column is tried once.
  * Nominatim usage policy: max 1 request per second and a real User-Agent. Do not remove the sleep.
  * Results are restricted to the study bounding box from config/config.yaml.
  * Nothing is guessed. A spot gets status:
        ok            one clear match inside the box
        ambiguous     the top matches are > 500 m apart  -> needs_review = yes
        coarse        an 'area' spot (neighbourhood centre only, not a road)  -> needs_review = yes
        not_found     no match inside the box
        override      you supplied the coordinates by hand
  * Use granularity road/junction for road closures; 'area' spots only mark a neighbourhood.

Usage:
    python scripts/geocode_spots.py --dry-run     # show queries only
    python scripts/geocode_spots.py               # needs internet, ~1 s per spot
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from urbanshield.config import load_config

UA = "UrbanShield-AI-research/0.1 (academic flood-accessibility study; contact: github.com/Sohan-Rana)"
URL = "https://nominatim.openstreetmap.org/search"
AMBIGUOUS_M = 500.0


def haversine_m(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin((p2 - p1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 6371000 * 2 * math.asin(math.sqrt(a))


def nominatim(query: str, bbox) -> list[dict]:
    west, south, east, north = bbox
    qs = urllib.parse.urlencode({
        "q": query, "format": "jsonv2", "limit": 5, "bounded": 1,
        "viewbox": f"{west},{north},{east},{south}", "countrycodes": "bd", "addressdetails": 0})
    req = urllib.request.Request(f"{URL}?{qs}", headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def lookup(q: str, bbox, cache: dict, cache_path: Path) -> list[dict]:
    """Cached Nominatim lookup (<= 1 request/second; stops on a network error instead of guessing)."""
    if q not in cache:
        try:
            cache[q] = nominatim(q, bbox)
        except (OSError, ValueError) as exc:
            cache_path.write_text(json.dumps(cache, indent=1), encoding="utf-8")
            sys.exit(f"Request failed for '{q}': {exc}\nProgress was cached; fix the network and re-run.")
        time.sleep(1.1)
    return cache[q]


def classify(results: list[dict], granularity: str) -> dict:
    """Pure function (testable offline): turn Nominatim results into a status row."""
    if not results:
        return {"status": "not_found", "needs_review": "yes", "lat": "", "lon": "", "display_name": ""}
    top = results[0]
    lat, lon = float(top["lat"]), float(top["lon"])
    status = "ok"
    if len(results) > 1:
        far = max(haversine_m(lat, lon, float(r["lat"]), float(r["lon"])) for r in results[1:])
        if far > AMBIGUOUS_M:
            status = "ambiguous"
    if granularity == "area" and status == "ok":
        status = "coarse"
    return {"status": status, "needs_review": "no" if status == "ok" else "yes",
            "lat": f"{lat:.6f}", "lon": f"{lon:.6f}", "display_name": top.get("display_name", "")}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--spots", default=str(ROOT / "research" / "waterlogging_spots.csv"))
    ap.add_argument("--overrides", default=str(ROOT / "research" / "spot_overrides.csv"))
    ap.add_argument("--out", default=str(ROOT / "research" / "waterlogging_spots_geocoded.csv"))
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    bbox = load_config()["study_area"]["bbox"]
    with open(a.spots, newline="", encoding="utf-8") as fh:
        spots = list(csv.DictReader(fh))
    over = {}
    if Path(a.overrides).exists():
        with open(a.overrides, newline="", encoding="utf-8") as fh:
            over = {r["spot_id"]: r for r in csv.DictReader(fh)}

    cache_path = ROOT / "data" / "interim" / "geocode_cache.json"
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}

    if a.dry_run:
        for s in spots:
            print(f"{s['spot_id']:5} [{s['granularity']:8}] {s['geocode_query']}")
        print(f"\n{len(spots)} spots; bbox {bbox}; {len(over)} manual overrides")
        return

    rows = []
    for s in spots:
        if s["spot_id"] in over:
            o = over[s["spot_id"]]
            res = {"status": "override", "needs_review": "no", "lat": o["lat"], "lon": o["lon"],
                   "display_name": o.get("note", "manual"), "query_used": "manual"}
        else:
            q = s["geocode_query"]
            results = lookup(q, bbox, cache, cache_path)
            used = q
            if not results and s.get("alt_query"):  # simpler fallback wording, only if the first query found nothing
                used = s["alt_query"]
                results = lookup(used, bbox, cache, cache_path)
            res = classify(results, s["granularity"])
            res["query_used"] = used
        rows.append({**s, **res})
        print(f"{s['spot_id']:5} {res['status']:10} {res['lat']:>10} {res['lon']:>11}  {s['name']}")
    cache_path.write_text(json.dumps(cache, indent=1), encoding="utf-8")

    with open(a.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    n = {k: sum(r["status"] == k for r in rows) for k in ("ok", "ambiguous", "coarse", "not_found", "override")}
    print(f"\nSaved {a.out}\nSummary: {n}\nOpen the file and check every row with needs_review = yes.")


if __name__ == "__main__":
    main()
