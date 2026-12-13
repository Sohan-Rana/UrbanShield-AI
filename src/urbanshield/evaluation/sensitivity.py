"""Sensitivity analysis: how results change with key modelling assumptions."""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..accessibility.network import accessibility_table, flood_scenario_graph


def edge_threshold_sensitivity(
    G, cell_flood_share, facilities, cell_to_node, n_cells, population,
    thresholds=(0.1, 0.2, 0.3, 0.5, 0.7), speed_factors=(0.0, 0.25, 0.5), max_time=120.0,
) -> pd.DataFrame:
    """Population-weighted access loss for combinations of the flooded-edge
    threshold and the speed factor applied to flooded roads."""
    rows = []
    pop = np.asarray(population, dtype=float)
    for thr in thresholds:
        for sf in speed_factors:
            H, affected = flood_scenario_graph(G, cell_flood_share, thr, sf)
            acc = accessibility_table(G, H, facilities, cell_to_node, n_cells, max_time)
            w = pop / pop.sum()
            rows.append({
                "edge_flood_share": thr,
                "flooded_speed_factor": sf,
                "n_edges_affected": len(affected),
                "pw_access_loss_min": float(np.sum(w * acc["access_loss"].values)),
                "pop_lost_access": float(pop[acc["any_lost"].values].sum()),
            })
    return pd.DataFrame(rows)


def threshold_flood_sensitivity(events_db, reference_db, permanent_water, water_thresholds=(-20, -19, -18, -17, -16)):
    """Flood extent (cells) per event across SAR water thresholds."""
    from ..geospatial.flood import detect_flood

    rows = []
    for t in water_thresholds:
        ext = [int(detect_flood(ev, reference_db, t, -3.0, permanent_water).sum()) for ev in events_db]
        rows.append({"vv_water_threshold_db": t, "mean_extent_cells": float(np.mean(ext)),
                     "max_extent_cells": int(np.max(ext))})
    return pd.DataFrame(rows)
