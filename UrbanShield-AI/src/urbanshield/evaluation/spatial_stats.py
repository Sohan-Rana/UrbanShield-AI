"""Spatial autocorrelation (PySAL / esda)."""
from __future__ import annotations

import geopandas as gpd
import numpy as np


def _weights(gdf: gpd.GeoDataFrame):
    import warnings

    from libpysal.weights import Queen

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        w = Queen.from_dataframe(gdf, use_index=False, silence_warnings=True)
    w.transform = "r"
    return w


def global_morans_i(gdf: gpd.GeoDataFrame, column: str, permutations: int = 999, seed: int = 42) -> dict:
    from esda.moran import Moran

    np.random.seed(seed)
    w = _weights(gdf)
    mi = Moran(gdf[column].values.astype(float), w, permutations=permutations)
    return {"variable": column, "I": float(mi.I), "expected_I": float(mi.EI),
            "z_sim": float(mi.z_sim), "p_sim": float(mi.p_sim)}


def local_morans_i(gdf: gpd.GeoDataFrame, column: str, permutations: int = 999,
                   alpha: float = 0.05, seed: int = 42) -> np.ndarray:
    """LISA cluster labels: HH, LL, HL, LH or 'ns' (not significant)."""
    from esda.moran import Moran_Local

    w = _weights(gdf)
    lisa = Moran_Local(gdf[column].values.astype(float), w, permutations=permutations, seed=seed)
    labels = np.array(["ns", "HH", "LH", "LL", "HL"], dtype=object)
    q = np.where(lisa.p_sim < alpha, lisa.q, 0)
    return labels[q]
