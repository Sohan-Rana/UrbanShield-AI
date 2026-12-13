"""Feature definitions and target construction."""
from __future__ import annotations

import numpy as np
import pandas as pd

# Features available BEFORE a flood scenario is simulated.
# Flood-scenario travel times are deliberately excluded to avoid target leakage.
FEATURES = [
    "elevation_m",
    "slope_pct",
    "dist_river_m",
    "rainfall_mm",
    "flood_frequency",
    "pop_density",
    "deprivation",
    "built_up",
    "road_density",
    "node_degree",
    "betweenness",
    "tt_base_hospital",
]

FEATURE_LABELS = {
    "elevation_m": "Elevation (m)",
    "slope_pct": "Slope (%)",
    "dist_river_m": "Distance to river (m)",
    "rainfall_mm": "Monsoon rainfall (mm)",
    "flood_frequency": "SAR flood frequency",
    "pop_density": "Population density",
    "deprivation": "Deprivation proxy",
    "built_up": "Built-up share",
    "road_density": "Road density (km/km²)",
    "node_degree": "Road node degree",
    "betweenness": "Network betweenness",
    "tt_base_hospital": "Baseline time to hospital",
}


def build_target(access_loss: pd.Series, any_lost: pd.Series | None = None, quantile: float = 0.75) -> pd.Series:
    """Binary 'high accessibility vulnerability' label.

    A cell is positive if its access loss is at or above the given quantile
    (computed over cells with non-zero loss would inflate positives, so the
    quantile is taken over all modelled cells) or if it lost access entirely.
    If the quantile equals zero (most cells unaffected), any positive loss counts.
    """
    thr = float(np.quantile(access_loss, quantile))
    y = access_loss > thr if thr == 0 else access_loss >= thr
    if any_lost is not None:
        y = y | any_lost.astype(bool)
    return y.astype(int)
