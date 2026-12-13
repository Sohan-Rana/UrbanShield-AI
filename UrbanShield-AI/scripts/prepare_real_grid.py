"""Build data/processed/grid.gpkg and the SAR arrays for real-data mode.

Inputs (place in data/raw/, see docs/real_data.md):
  boundary.gpkg            study-area polygon (e.g. DNCC+DSCC from HDX)
  dem.tif                  Copernicus DEM / SRTM
  worldpop.tif             WorldPop population count
  chirps_monsoon.tif       CHIRPS monsoon rainfall total
  sar/event_*.tif          Sentinel-1 VV (dB) per flood event (from GEE)
  sar/dry_*.tif            Sentinel-1 VV (dB) dry-season scenes
  deprivation.gpkg         (optional) ward-level deprivation index, column 'deprivation'

All rasters are resampled to the analysis grid (cell_size_m in config.yaml).
"""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from urbanshield.config import load_config
from urbanshield.preprocessing.grid import make_grid

RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"


def resample_to_grid(path, bounds, shape, crs, resampling="average"):
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.transform import from_bounds
    from rasterio.warp import reproject

    dst = np.full(shape, np.nan, dtype="float32")
    with rasterio.open(path) as src:
        reproject(
            source=rasterio.band(src, 1), destination=dst,
            dst_transform=from_bounds(*bounds, shape[1], shape[0]), dst_crs=crs,
            resampling=getattr(Resampling, resampling), dst_nodata=np.nan,
        )
    return dst


def main():
    import geopandas as gpd

    cfg = load_config()
    crs = cfg["study_area"]["crs_projected"]
    cs = cfg["grid"]["cell_size_m"]
    boundary = gpd.read_file(RAW / "boundary.gpkg").to_crs(crs)
    xmin, ymin, xmax, ymax = boundary.total_bounds
    n_cols = int(np.ceil((xmax - xmin) / cs))
    n_rows = int(np.ceil((ymax - ymin) / cs))
    xmax, ymin = xmin + n_cols * cs, ymax - n_rows * cs
    bounds, shape = (xmin, ymin, xmax, ymax), (n_rows, n_cols)
    grid = make_grid(n_rows, n_cols, cs, xmin, ymax, crs)

    dem = resample_to_grid(RAW / "dem.tif", bounds, shape, crs)
    grid["elevation_m"] = dem.ravel()
    gy, gx = np.gradient(np.nan_to_num(dem, nan=np.nanmean(dem)), cs)
    grid["slope_pct"] = (np.hypot(gx, gy) * 100).ravel()
    grid["population"] = resample_to_grid(RAW / "worldpop.tif", bounds, shape, crs, "sum").ravel()
    grid["pop_density"] = grid["population"] / ((cs / 1000) ** 2)
    grid["rainfall_mm"] = resample_to_grid(RAW / "chirps_monsoon.tif", bounds, shape, crs, "bilinear").ravel()

    events = sorted((RAW / "sar").glob("event_*.tif"))
    dry = sorted((RAW / "sar").glob("dry_*.tif"))
    ev = np.stack([resample_to_grid(p, bounds, shape, crs) for p in events])
    dr = np.stack([resample_to_grid(p, bounds, shape, crs) for p in dry])
    np.save(OUT / "sar_events.npy", ev)
    np.save(OUT / "sar_dry_stack.npy", dr)
    np.save(OUT / "sar_reference.npy", np.nanmedian(dr, axis=0))

    water = (np.nanmedian(dr, axis=0) < cfg["flood"]["vv_water_threshold_db"]).ravel()
    grid["is_river"] = water
    # distance to permanent water (metres) on the grid
    from scipy.ndimage import distance_transform_edt

    grid["dist_river_m"] = (distance_transform_edt(~water.reshape(shape)) * cs).ravel()
    grid["built_up"] = np.nan  # TODO: add from ESA WorldCover / GHSL built-up share

    dep_path = RAW / "deprivation.gpkg"
    if dep_path.exists():
        dep = gpd.read_file(dep_path).to_crs(crs)[["deprivation", "geometry"]]
        cent = grid.copy()
        cent["geometry"] = grid.centroid
        j = gpd.sjoin(cent, dep, how="left", predicate="within")
        grid["deprivation"] = j.groupby(level=0)["deprivation"].first().values
    else:
        grid["deprivation"] = np.nan
        print("WARNING: no deprivation layer — add one before modelling.")

    # Keep the full rectangular grid so cell_id stays aligned with the SAR arrays;
    # cells outside the study area get zero population and are excluded from modelling.
    inside = grid.intersects(boundary.union_all())
    grid["in_study_area"] = inside
    grid.loc[~inside, "population"] = 0
    OUT.mkdir(parents=True, exist_ok=True)
    grid.to_file(OUT / "grid.gpkg", driver="GPKG")
    print(f"Saved grid with {len(grid)} cells and {len(events)} SAR events to {OUT}")


if __name__ == "__main__":
    main()
