"""Analysis-grid construction and raster-to-grid helpers."""
from __future__ import annotations

import geopandas as gpd
import numpy as np
from shapely.geometry import box


def make_grid(
    n_rows: int,
    n_cols: int,
    cell_size: float,
    origin_x: float,
    origin_y: float,
    crs: str,
) -> gpd.GeoDataFrame:
    """Create a regular square analysis grid.

    Row 0 is the northern-most row (matches raster array orientation).
    ``origin_x``/``origin_y`` is the north-west (top-left) corner.
    """
    rows, cols = np.meshgrid(np.arange(n_rows), np.arange(n_cols), indexing="ij")
    rows = rows.ravel()
    cols = cols.ravel()
    x0 = origin_x + cols * cell_size
    y1 = origin_y - rows * cell_size
    geoms = [box(a, b - cell_size, a + cell_size, b) for a, b in zip(x0, y1)]
    gdf = gpd.GeoDataFrame(
        {"cell_id": np.arange(n_rows * n_cols), "row": rows, "col": cols},
        geometry=geoms,
        crs=crs,
    )
    return gdf


def cell_index(row: int, col: int, n_cols: int) -> int:
    """Flat cell index from (row, col)."""
    return int(row * n_cols + col)


def array_to_grid(arr: np.ndarray) -> np.ndarray:
    """Flatten a (rows, cols) raster aligned 1:1 with the grid to a column vector."""
    return np.asarray(arr).ravel()


def block_ids(rows: np.ndarray, cols: np.ndarray, block_size: int) -> np.ndarray:
    """Assign each cell to a square spatial block (used for spatial CV)."""
    br = np.asarray(rows) // block_size
    bc = np.asarray(cols) // block_size
    n_bc = int(np.max(bc)) + 1
    return (br * n_bc + bc).astype(int)
