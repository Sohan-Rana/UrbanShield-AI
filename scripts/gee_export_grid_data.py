"""Export ALL real raster layers for Dhaka from Google Earth Engine on the analysis grid.

One multi-band GeoTIFF is exported to your Google Drive (folder "UrbanShieldAI"),
already aligned to the 250 m analysis grid (EPSG:32646), so no resampling is
needed later.

Bands
-----
elevation_m       SRTM 30 m, mean per cell
slope_pct         slope from SRTM, mean per cell
population        people per cell (source chosen with --pop-source; default WorldPop 2020)
rainfall_mm       CHIRPS daily, Jun-Sep total of --rain-year, per cell
built_up          ESA WorldCover 10 m, share of built-up (class 50) per cell
perm_water_share  JRC Global Surface Water (occurrence >= 80), share per cell
dist_river_m      distance (m) from each cell to the nearest permanent-water cell
flood_<event>     Sentinel-1 flood share per cell for each event in the CSV (open-water darkening)
dvv_<event>       mean VV change in dB (event minus same-orbit dry reference); diagnostic
dvh_<event>       mean VH change in dB; diagnostic (VH is less affected by wind/roughness)
urbinc_<event>    share of BUILT-UP 10 m pixels whose VV rose by >= 3 dB (double-bounce increase =
                  the usual radar sign of flooded streets between buildings); empty where no built-up
evwet_*_<event>   event minus a PRE-EVENT WET-SEASON baseline (same orbit, --wet-start/--wet-end): removes the
                  monsoon-wetness shift that a dry-season reference cannot separate from flooding
wet_dvv           wet-baseline minus dry reference: how much the monsoon alone raises VV
ctrl_dvv, ctrl_urbinc  same two numbers for a DRY control scene (Dec 2025, same orbit): the false-alarm
                  baseline. A flood signal only counts if it clearly exceeds this control.

Flood share = fraction of 10 m pixels flooded inside the cell (change detection:
VV < -18 dB and >= 3 dB darker than the SAME-orbit dry-season median).

Usage
-----
    python scripts/gee_export_grid_data.py --project urbanshield-ai-517619 --dry-run
    python scripts/gee_export_grid_data.py --project urbanshield-ai-517619

Then watch https://code.earthengine.google.com/tasks and download the GeoTIFF from
Drive into data/raw/ (see docs/real_data.md).

NOTE: dataset IDs were written from the public GEE catalog; if a task fails with
"asset not found", check the ID in the catalog and adjust the constant below.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from urbanshield.config import load_config

SRTM = "USGS/SRTMGL1_003"
# population candidates: (asset, kind, band, filters). Compare them with scripts/check_population_sources.py
POP_SOURCES = {
    "worldpop_old": ("WorldPop/GP/100m/pop", "collection", "population", {"country": "BGD", "year": 2020}),
    "worldpop_r2025a": ("WorldPop/GP/100m/R2025A/v1/pop", "collection", "population",
                        {"country": "BGD", "year": 2020}),
    "ghs_pop": ("JRC/GHSL/P2023A/GHS_POP/2020", "image", "population_count", {}),
}
CHIRPS = "UCSB-CHG/CHIRPS/DAILY"
WORLDCOVER = "ESA/WorldCover/v200"
EXPORT_NAME = "urbanshield_grid_stack"


def grid_extent(bbox, crs: str, cell: float):
    """Snap the lon/lat bbox to the analysis grid in projected coordinates."""
    from pyproj import Transformer

    w, s, e, n = bbox
    tr = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
    pts = [tr.transform(x, y) for x, y in ((w, s), (w, n), (e, s), (e, n))]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    xmin = math.floor(min(xs) / cell) * cell
    xmax = math.ceil(max(xs) / cell) * cell
    ymin = math.floor(min(ys) / cell) * cell
    ymax = math.ceil(max(ys) / cell) * cell
    return xmin, ymin, xmax, ymax


def band_names(events: list[dict]) -> list[str]:
    base = ["elevation_m", "slope_pct", "population", "rainfall_mm", "built_up",
            "perm_water_share", "dist_river_m"]
    per_event = []
    for e in events:
        n = e["name"]
        per_event += [f"flood_{n}", f"dvv_{n}", f"dvh_{n}", f"urbinc_{n}",
                      f"evwet_dvv_{n}", f"evwet_dvh_{n}", f"evwet_urbinc_{n}"]
    return base + per_event + ["ctrl_dvv", "ctrl_urbinc", "wet_dvv"]


def _s1_pol(ee, region, start, end, rel_orbit, pol):
    """Sentinel-1 IW collection for one polarisation on one relative orbit, focal-median smoothed."""
    col = (ee.ImageCollection("COPERNICUS/S1_GRD").filterBounds(region).filterDate(start, end)
           .filter(ee.Filter.eq("instrumentMode", "IW"))
           .filter(ee.Filter.listContains("transmitterReceiverPolarisation", pol))
           .filter(ee.Filter.eq("relativeOrbitNumber_start", int(rel_orbit)))
           .select(pol))
    return col.map(lambda i: i.focal_median(50, "circle", "meters").copyProperties(i, i.propertyNames()))


def build_stack(ee, cfg, events, ref_years, rain_year, extent, pop_source="worldpop_old",
                wet=("2026-06-01", "2026-07-10")):
    from urbanshield.geospatial.gee_flood import dry_reference, flood_mask, jrc_permanent_water, s1_collection

    crs = cfg["study_area"]["crs_projected"]
    cell = cfg["grid"]["cell_size_m"]
    fl = cfg["flood"]
    xmin, ymin, xmax, ymax = extent
    region = ee.Geometry.Rectangle([xmin, ymin, xmax, ymax], proj=crs, geodesic=False)
    grid_proj = ee.Projection(crs, [cell, 0, xmin, 0, -cell, ymax])

    def to_grid(img, reducer, native_scale):
        """Aggregate an image to the analysis grid with the given reducer."""
        return (img.reproject(crs=crs, scale=native_scale)
                   .reduceResolution(reducer=reducer, maxPixels=4096)
                   .reproject(grid_proj))

    mean = ee.Reducer.mean()

    dem = ee.Image(SRTM).select("elevation")
    elevation = to_grid(dem, mean, 30).rename("elevation_m")
    slope_pct = (ee.Terrain.slope(dem).multiply(math.pi / 180).tan().multiply(100))
    slope = to_grid(slope_pct, mean, 30).rename("slope_pct")

    # Population: convert to density (persons/m2) on the NATIVE pixels, average to the grid, then multiply
    # by the cell area. (reduceResolution(sum) returned a mean, which under-counted people ~6x.)
    asset, kind, pband, pflt = POP_SOURCES[pop_source]
    if kind == "collection":
        pcol = ee.ImageCollection(asset)
        for k, v in pflt.items():
            pcol = pcol.filter(ee.Filter.eq(k, v))
        pop_native = pcol.mosaic().select(pband).setDefaultProjection(pcol.first().projection())
    else:
        pop_native = ee.Image(asset).select(pband)
    # unmask(0): water / no-data pixels are masked in WorldPop; without this the mean is taken over land
    # pixels only and then multiplied by the FULL cell area (over-counts cells that contain river).
    density = pop_native.unmask(0).divide(ee.Image.pixelArea())
    population = (density.reduceResolution(reducer=mean, maxPixels=4096).reproject(grid_proj)
                  .multiply(cell * cell).rename("population"))

    rain = (ee.ImageCollection(CHIRPS).filterDate(f"{rain_year}-06-01", f"{rain_year}-10-01")
            .select("precipitation").sum())
    rainfall = rain.resample("bilinear").reproject(grid_proj).rename("rainfall_mm")

    wc = ee.ImageCollection(WORLDCOVER).first().select("Map")
    built_up = to_grid(wc.eq(50).toFloat(), mean, 10).rename("built_up")

    pw = jrc_permanent_water(region)
    pw_share = to_grid(pw.toFloat(), mean, 30).rename("perm_water_share")
    water_cells = pw_share.gte(0.5)
    dist = (water_cells.Not().fastDistanceTransform(64).sqrt().multiply(cell)
            .reproject(grid_proj).rename("dist_river_m"))

    bands = [elevation, slope, population, rainfall, built_up, pw_share, dist]
    built = ee.ImageCollection(WORLDCOVER).first().select("Map").eq(50)
    inc_db = 3.0  # VV increase (dB) that counts as a double-bounce rise
    ref_start, ref_end = f"{min(ref_years)}-01-01", f"{max(ref_years)}-03-28"

    def change(orbit, start, end, pol):
        ref = _s1_pol(ee, region, ref_start, ref_end, orbit, pol).median()
        ev_img = _s1_pol(ee, region, start, end, orbit, pol).mean()
        return ev_img, ev_img.subtract(ref)

    for ev in events:
        orbit = int(ev["orbit"])
        ref = dry_reference(region, ref_years, relative_orbit=orbit)
        img = s1_collection(region, ev["start"], ev["end"], relative_orbit=orbit).mean()
        fm = flood_mask(img, ref, fl["vv_water_threshold_db"], fl["change_threshold_db"], pw)
        _, d_vv = change(orbit, ev["start"], ev["end"], "VV")
        _, d_vh = change(orbit, ev["start"], ev["end"], "VH")
        bands.append(to_grid(fm.toFloat(), mean, 10).rename(f"flood_{ev['name']}"))
        bands.append(to_grid(d_vv, mean, 10).rename(f"dvv_{ev['name']}"))
        bands.append(to_grid(d_vh, mean, 10).rename(f"dvh_{ev['name']}"))
        inc = d_vv.gte(inc_db).toFloat().updateMask(built)
        bands.append(to_grid(inc, mean, 10).rename(f"urbinc_{ev['name']}"))
        # event vs a pre-event WET-season baseline on the same orbit (no flood reported in that window)
        ev_vv, ev_vh = (_s1_pol(ee, region, ev["start"], ev["end"], orbit, p_).mean() for p_ in ("VV", "VH"))
        wet_vv, wet_vh = (_s1_pol(ee, region, wet[0], wet[1], orbit, p_).mean() for p_ in ("VV", "VH"))
        e_vv, e_vh = ev_vv.subtract(wet_vv), ev_vh.subtract(wet_vh)
        bands.append(to_grid(e_vv, mean, 10).rename(f"evwet_dvv_{ev['name']}"))
        bands.append(to_grid(e_vh, mean, 10).rename(f"evwet_dvh_{ev['name']}"))
        e_inc = e_vv.gte(inc_db).toFloat().updateMask(built)
        bands.append(to_grid(e_inc, mean, 10).rename(f"evwet_urbinc_{ev['name']}"))

    # Dry control (December 2025, same orbit as the first event): how much "change" appears with NO flood.
    orbit0 = int(events[0]["orbit"])
    _, c_vv = change(orbit0, "2025-12-01", "2026-01-01", "VV")
    bands.append(to_grid(c_vv, mean, 10).rename("ctrl_dvv"))
    c_inc = c_vv.gte(inc_db).toFloat().updateMask(built)
    bands.append(to_grid(c_inc, mean, 10).rename("ctrl_urbinc"))
    _, w_vv = change(orbit0, wet[0], wet[1], "VV")
    bands.append(to_grid(w_vv, mean, 10).rename("wet_dvv"))
    return ee.Image.cat(bands).clip(region).toFloat(), region, pop_native


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", required=True, help="Earth Engine cloud project id")
    ap.add_argument("--events", default=str(ROOT / "research" / "flood_events.csv"))
    ap.add_argument("--ref-years", nargs="+", type=int, default=[2026],
                    help="years whose Jan-Mar scenes form the dry reference")
    ap.add_argument("--rain-year", type=int, default=2026, help="year of the Jun-Sep rainfall total")
    ap.add_argument("--pop-source", choices=list(POP_SOURCES), default="worldpop_old")
    ap.add_argument("--skip-check", action="store_true", help="do not abort if the population self-check fails")
    ap.add_argument("--wet-start", default="2026-06-01", help="pre-event WET-season baseline window (no flood)")
    ap.add_argument("--wet-end", default="2026-07-10")
    ap.add_argument("--dry-run", action="store_true", help="print the plan only; do not contact Earth Engine")
    a = ap.parse_args()

    cfg = load_config()
    cell = cfg["grid"]["cell_size_m"]
    crs = cfg["study_area"]["crs_projected"]
    with open(a.events, newline="", encoding="utf-8") as fh:
        events = [r for r in csv.DictReader(fh) if r.get("name")]
    if not events:
        sys.exit("No events in the CSV.")
    for e in events:
        if not e.get("orbit"):
            sys.exit(f"Event {e['name']}: add the relative orbit number (column 'orbit').")

    extent = grid_extent(cfg["study_area"]["bbox"], crs, cell)
    xmin, ymin, xmax, ymax = extent
    n_cols, n_rows = int((xmax - xmin) / cell), int((ymax - ymin) / cell)
    names = band_names(events)
    meta = {"crs": crs, "cell_size_m": cell, "xmin": xmin, "ymax": ymax, "n_rows": n_rows, "n_cols": n_cols,
            "bands": names, "events": events, "ref_years": a.ref_years, "rain_year": a.rain_year,
            "export_name": EXPORT_NAME}
    out = ROOT / "data" / "raw"
    out.mkdir(parents=True, exist_ok=True)
    (out / "gee_bands.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"Grid: {n_rows} rows x {n_cols} cols of {cell} m ({n_rows * n_cols} cells) in {crs}")
    print("Bands:", ", ".join(names))
    print(f"Saved band list -> {out / 'gee_bands.json'}")
    if a.dry_run:
        print("Dry run: nothing sent to Earth Engine.")
        return

    import ee

    ee.Initialize(project=a.project)
    stack, region, pop_native = build_stack(ee, cfg, events, a.ref_years, a.rain_year, extent, a.pop_source,
                                           wet=(a.wet_start, a.wet_end))

    for ev in events:
        n_wet = (ee.ImageCollection("COPERNICUS/S1_GRD").filterBounds(region).filterDate(a.wet_start, a.wet_end)
                 .filter(ee.Filter.eq("relativeOrbitNumber_start", int(ev["orbit"]))).size().getInfo())
        print(f"Wet baseline scenes on orbit {ev['orbit']} ({a.wet_start}..{a.wet_end}): {n_wet}")
        if n_wet == 0:
            sys.exit("No wet-season baseline scene on that orbit: widen --wet-start/--wet-end. Export NOT started.")

    # Self-check: the grid population total must match the source total over the same region.
    # Use the source's OWN pixel size (WorldPop = 1/1200 deg ~ 92.8 m, not 100 m), else pixels are under-counted.
    native_scale = pop_native.projection().nominalScale()
    native_total = next(iter(pop_native.reduceRegion(ee.Reducer.sum(), region, scale=native_scale,
                                                     maxPixels=int(1e10)).getInfo().values()))
    grid_total = stack.select("population").reduceRegion(ee.Reducer.sum(), region, scale=cell, crs=crs,
                                                         maxPixels=int(1e9)).getInfo()["population"]
    ratio = grid_total / native_total if native_total else float("nan")
    print(f"Population check ({a.pop_source}): source {native_total:,.0f} vs grid {grid_total:,.0f} "
          f"(ratio {ratio:.3f})")
    if not (0.9 <= ratio <= 1.1) and not a.skip_check:
        sys.exit("Population check FAILED (ratio outside 0.90-1.10). Export NOT started. "
                 "Send this output to Claude, or re-run with --skip-check to export anyway.")
    task = ee.batch.Export.image.toDrive(
        image=stack, description=EXPORT_NAME, folder="UrbanShieldAI", fileNamePrefix=EXPORT_NAME,
        region=region, crs=crs, crsTransform=[cell, 0, xmin, 0, -cell, ymax],
        maxPixels=int(1e9), fileFormat="GeoTIFF",
    )
    task.start()
    print(f"Export started: {EXPORT_NAME}. Track it at https://code.earthengine.google.com/tasks")
    print("When it finishes, download the .tif from Drive/UrbanShieldAI into data/raw/")


if __name__ == "__main__":
    main()
