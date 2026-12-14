"""Turn the GeoTIFF exported by gee_export_grid_data.py into pipeline inputs.

Reads  data/raw/urbanshield_grid_stack.tif  and  data/raw/gee_bands.json
Writes data/processed/grid.gpkg            per-cell attributes (cell_id, row, col, ...)
       data/processed/flood_share.npy      (n_events, rows, cols) share of cell flooded
       data/processed/permanent_water.npy  (rows, cols) bool
       data/processed/events.json          event names in the same order
       outputs/real_check/*.png            quick visual checks of every layer

It does NOT invent anything: layers that are missing stay NaN and are reported.
Deprivation is not available from Earth Engine; it stays NaN until you add a
ward-level layer (see docs/real_data.md).

Usage:
    python scripts/prepare_real_from_gee.py
    python scripts/prepare_real_from_gee.py --tif path/to/stack.tif --flood-share-threshold 0.5
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from urbanshield.preprocessing.grid import make_grid


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tif", default=str(ROOT / "data" / "raw" / "urbanshield_grid_stack.tif"))
    ap.add_argument("--bands", default=str(ROOT / "data" / "raw" / "gee_bands.json"))
    ap.add_argument("--flood-share-threshold", type=float, default=0.5,
                    help="cell counts as flooded if >= this share of its 10 m pixels flooded")
    ap.add_argument("--out", default=str(ROOT / "data" / "processed"))
    ap.add_argument("--checks", default=str(ROOT / "outputs" / "real_check"))
    a = ap.parse_args()

    import rasterio

    meta = json.loads(Path(a.bands).read_text(encoding="utf-8"))
    names = meta["bands"]
    with rasterio.open(a.tif) as src:
        data = src.read().astype("float32")
        tr, crs = src.transform, src.crs
        nodata = src.nodata
    if data.shape[0] != len(names):
        sys.exit(f"Band count mismatch: tif has {data.shape[0]}, gee_bands.json lists {len(names)}.")
    if nodata is not None:
        data[data == nodata] = np.nan
    cell = abs(tr.a)
    origin_x, origin_y = tr.c, tr.f
    # Earth Engine can pad the export by a row/column that is entirely empty: crop such edges.
    valid = ~np.isnan(data[0])
    rows_ok, cols_ok = np.where(valid.any(axis=1))[0], np.where(valid.any(axis=0))[0]
    r0, r1, c0, c1 = rows_ok[0], rows_ok[-1] + 1, cols_ok[0], cols_ok[-1] + 1
    if (r0, r1, c0, c1) != (0, data.shape[1], 0, data.shape[2]):
        print(f"Cropped empty edge rows/cols: rows {r0}:{r1}, cols {c0}:{c1} "
              f"(was {data.shape[1]} x {data.shape[2]})")
        data = data[:, r0:r1, c0:c1]
        origin_x += c0 * cell
        origin_y -= r0 * cell
    n_bands, n_rows, n_cols = data.shape
    print(f"Loaded {n_bands} bands, {n_rows} x {n_cols} cells of {cell:g} m, CRS {crs}")
    if abs(cell - meta["cell_size_m"]) > 1e-6:
        sys.exit("Cell size differs from the plan; re-export with the same config.")

    layer = {n: data[i] for i, n in enumerate(names)}
    grid = make_grid(n_rows, n_cols, cell, origin_x, origin_y, str(crs))

    def col(name):
        return layer[name].ravel()

    grid["elevation_m"] = col("elevation_m")
    grid["slope_pct"] = col("slope_pct")
    grid["pop_missing"] = np.isnan(col("population"))
    grid["population"] = np.nan_to_num(col("population"), nan=0.0)
    grid["pop_density"] = grid["population"] / ((cell / 1000) ** 2)
    grid["rainfall_mm"] = col("rainfall_mm")
    grid["built_up"] = col("built_up")
    pw = np.nan_to_num(layer["perm_water_share"], nan=0.0) >= 0.5
    grid["is_river"] = pw.ravel()
    # distance to permanent water computed here (the Earth Engine distance band is not used)
    from scipy.ndimage import distance_transform_edt

    if pw.any():
        grid["dist_river_m"] = (distance_transform_edt(~pw) * cell).ravel()
    else:
        grid["dist_river_m"] = np.nan
        print("WARNING: no permanent-water cells found; dist_river_m left empty.")
    layer["dist_river_m"] = grid["dist_river_m"].to_numpy().reshape(n_rows, n_cols)
    grid["deprivation"] = np.nan

    ev_names = [e["name"] for e in meta["events"]]
    shares = np.stack([np.nan_to_num(layer[f"flood_{n}"], nan=0.0) for n in ev_names])
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    grid.to_file(out / "grid.gpkg", driver="GPKG")
    np.save(out / "flood_share.npy", shares)
    np.save(out / "permanent_water.npy", pw)
    (out / "events.json").write_text(json.dumps(ev_names), encoding="utf-8")

    # ---- report what we actually have ---------------------------------------
    print("\nLayer check (NaN share / min / mean / max):")
    for n in names:
        v = layer[n]
        nan = float(np.isnan(v).mean())
        print(f"  {n:<28} nan={nan:5.1%}  min={np.nanmin(v):10.3f}  mean={np.nanmean(v):10.3f}  max={np.nanmax(v):10.3f}")
    print(f"\nTotal population in grid: {grid['population'].sum():,.0f} "
          f"({int(grid['pop_missing'].sum())} cells had no population value and were set to 0)")
    dense = grid["built_up"] > 0.5
    print(f"Mean population density in dense built-up cells: "
          f"{grid.loc[dense, 'pop_density'].mean():,.0f} persons/km2  <- sanity-check this against known Dhaka densities")
    built = layer["built_up"] > 0.5
    for n, sh in zip(ev_names, shares, strict=True):
        flooded = sh >= a.flood_share_threshold
        print(f"Event {n}: {int(flooded.sum())} cells flooded (>= {a.flood_share_threshold:.0%} share) "
              f"= {flooded.mean():.1%} of the grid; {int((flooded & built).sum())} of them in dense built-up cells")
    print("\nWARNING: 'deprivation' is empty (NaN). Add a ward-level layer before modelling/inequality analysis.")

    # ---- quick PNG checks -----------------------------------------------------
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    chk = Path(a.checks)
    chk.mkdir(parents=True, exist_ok=True)
    n_plots = len(names)
    cols = 3
    rows = int(np.ceil(n_plots / cols))
    fig, axes = plt.subplots(rows, cols, figsize=(5 * cols, 4.2 * rows))
    for ax, n in zip(np.atleast_1d(axes).ravel(), names, strict=False):
        im = ax.imshow(layer[n], cmap="viridis")
        ax.set_title(n, fontsize=9)
        ax.axis("off")
        plt.colorbar(im, ax=ax, shrink=0.7)
    for ax in np.atleast_1d(axes).ravel()[n_plots:]:
        ax.axis("off")
    fig.tight_layout()
    fig.savefig(chk / "all_layers.png", dpi=120)
    print(f"\nSaved {out / 'grid.gpkg'} and flood arrays. Visual check: {chk / 'all_layers.png'}")


if __name__ == "__main__":
    main()
