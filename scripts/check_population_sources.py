"""Compare population sources over the study bbox on Earth Engine (read-only, exports nothing).

WorldPop 2020 gave a total that looks far too low for central Dhaka, so this prints the
total of several candidate datasets side by side. Each candidate is tried independently;
a failure just prints the reason. Pick the source whose total is plausible against the
BBS Census 2022 for the same area, and tell me which one.

    python scripts/check_population_sources.py --project urbanshield-ai-517619
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from urbanshield.config import load_config

CANDIDATES = [
    # (label, asset id, kind, band, optional filters)
    ("WorldPop old (deprecated) BGD 2020", "WorldPop/GP/100m/pop", "collection", "population",
     {"country": "BGD", "year": 2020}),
    ("WorldPop R2025A", "WorldPop/GP/100m/R2025A/v1/pop", "collection", None, {}),
    ("GHS-POP 2020 (JRC GHSL)", "JRC/GHSL/P2023A/GHS_POP/2020", "image", "population_count", {}),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    a = ap.parse_args()
    import ee

    ee.Initialize(project=a.project)
    bbox = load_config()["study_area"]["bbox"]
    region = ee.Geometry.Rectangle(bbox)
    print(f"Study bbox (lon/lat): {bbox}")
    for label, asset, kind, band, flt in CANDIDATES:
        print(f"\n== {label}  [{asset}]")
        try:
            if kind == "collection":
                col = ee.ImageCollection(asset)
                for k, v in flt.items():
                    col = col.filter(ee.Filter.eq(k, v))
                n = col.size().getInfo()
                first = col.first()
                print("  images:", n, "| bands:", first.bandNames().getInfo(),
                      "| properties:", first.propertyNames().getInfo()[:12])
                img = col.mosaic() if n > 1 else first
            else:
                img = ee.Image(asset)
                print("  bands:", img.bandNames().getInfo())
            b = band or img.bandNames().getInfo()[0]
            total = img.select(b).reduceRegion(ee.Reducer.sum(), region, scale=img.select(b).projection().nominalScale(), maxPixels=int(1e10)).getInfo()
            print(f"  band '{b}' total over bbox: {next(iter(total.values())):,.0f}")
        except Exception as exc:  # noqa: BLE001
            print("  FAILED:", str(exc)[:300])


if __name__ == "__main__":
    main()
