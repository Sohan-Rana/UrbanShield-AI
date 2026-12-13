"""Synthetic demo city generator.

IMPORTANT: everything produced here is SYNTHETIC. It exists so the full
pipeline can be run, tested and demonstrated without downloading real data.
It must never be reported as observations or findings about Dhaka.

The generator imitates the *structure* of a deltaic city: a river channel,
low-lying floodplains, a denser urban core, a road lattice with arterials
and a small set of essential facilities.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import geopandas as gpd
import networkx as nx
import numpy as np
from scipy.ndimage import gaussian_filter

from .grid import make_grid


@dataclass
class DemoCity:
    grid: gpd.GeoDataFrame                 # per-cell attributes
    sar_events: np.ndarray                 # (n_events, rows, cols) VV dB during floods
    sar_reference: np.ndarray              # (rows, cols) dry-season reference VV dB
    sar_dry_stack: np.ndarray              # (n_dry, rows, cols) dry-season scenes
    graph: nx.Graph                        # road network; nodes carry x, y, cell_id
    facilities: gpd.GeoDataFrame           # point facilities with 'type'
    meta: dict = field(default_factory=dict)


def _smooth_noise(rng, shape, sigma):
    z = gaussian_filter(rng.normal(size=shape), sigma=sigma)
    z = (z - z.min()) / (z.max() - z.min() + 1e-9)
    return z


def generate_demo_city(cfg: dict) -> DemoCity:
    d = cfg["demo"]
    seed = cfg["project"]["random_seed"]
    rng = np.random.default_rng(seed)
    nr, nc = d["n_rows"], d["n_cols"]
    cs = cfg["grid"]["cell_size_m"]
    crs = cfg["study_area"]["crs_projected"]

    grid = make_grid(nr, nc, cs, d["origin_x"], d["origin_y"], crs)
    rr, cc = np.meshgrid(np.arange(nr), np.arange(nc), indexing="ij")

    # --- River: meandering channel running north -> south ---------------
    river_col = (nc * 0.35 + 4 * np.sin(np.arange(nr) / 6.0)).astype(int)
    dist_river = np.abs(cc - river_col[:, None]).astype(float) * cs  # metres
    river_mask = dist_river == 0

    # --- Terrain: rising away from river + smooth noise ------------------
    elev = 2.0 + 0.0012 * dist_river + 6.0 * _smooth_noise(rng, (nr, nc), 5)
    elev[river_mask] = 0.5
    slope = np.hypot(*np.gradient(elev, cs)) * 100  # percent

    # --- Rainfall (mm, monsoon total) ------------------------------------
    rainfall = 1700 + 400 * _smooth_noise(rng, (nr, nc), 8)

    # --- Population: dense core in the east-centre -----------------------
    core_r, core_c = nr * 0.45, nc * 0.62
    core = np.exp(-(((rr - core_r) / (nr * 0.28)) ** 2 + ((cc - core_c) / (nc * 0.3)) ** 2))
    pop = (300 + 4200 * core * (0.6 + 0.8 * _smooth_noise(rng, (nr, nc), 3))).round()
    pop[river_mask] = 0
    # informal settlements on low floodplain near the river
    informal = (dist_river > 0) & (dist_river <= 3 * cs) & (elev < 4.5)
    pop[informal] *= 1.6
    pop_density = pop / ((cs / 1000) ** 2)  # persons per km^2

    # --- Deprivation proxy (0-1): higher on low land and informal areas --
    deprivation = np.clip(
        0.35 * (1 - (elev - elev.min()) / (np.ptp(elev) + 1e-9))
        + 0.35 * informal
        + 0.3 * _smooth_noise(rng, (nr, nc), 4),
        0,
        1,
    )

    # --- Built-up share ---------------------------------------------------
    built_up = np.clip(0.2 + 0.75 * core + 0.1 * rng.normal(size=(nr, nc)), 0, 1)
    built_up[river_mask] = 0

    # --- SAR simulation ---------------------------------------------------
    # Dry reference: land ~ -8 dB, water ~ -22 dB, built-up brighter.
    def land_db():
        return -8 + 3 * built_up + rng.normal(0, 1.2, (nr, nc))

    n_dry = 6
    dry_stack = np.stack([land_db() for _ in range(n_dry)])
    dry_stack[:, river_mask] = -22 + rng.normal(0, 1.0, (n_dry, int(river_mask.sum())))
    reference = np.median(dry_stack, axis=0)

    # Flood events: water level rises; low cells under level flood.
    n_ev = d["n_flood_events"]
    events = []
    levels = rng.uniform(3.0, 5.5, n_ev)
    for lvl in levels:
        local = elev + 0.8 * rng.normal(size=(nr, nc)) - 0.0004 * rainfall * rng.uniform(0.6, 1.0)
        flooded = (local + 0.6) < lvl
        img = land_db()
        # Urban double-bounce: dense built-up cells are partly missed by SAR (a known limitation)
        detectable = flooded & (rng.uniform(size=(nr, nc)) > 0.35 * built_up)
        img[detectable] = -21 + rng.normal(0, 1.5, int(detectable.sum()))
        img[river_mask] = -22 + rng.normal(0, 1.0, int(river_mask.sum()))
        events.append(img)
    events = np.stack(events)

    # --- Road network: lattice with arterials and a few bridges ---------
    G = nx.Graph()
    for r in range(nr):
        for c in range(nc):
            cid = r * nc + c
            x = d["origin_x"] + (c + 0.5) * cs
            y = d["origin_y"] - (r + 0.5) * cs
            G.add_node(cid, x=x, y=y, cell_id=cid)
    arterial_rows = set(range(4, nr, 9))
    arterial_cols = set(range(5, nc, 10))
    bridge_rows = set(range(6, nr, 12))
    for r in range(nr):
        for c in range(nc):
            u = r * nc + c
            for dr, dc in ((0, 1), (1, 0)):
                r2, c2 = r + dr, c + dc
                if r2 >= nr or c2 >= nc:
                    continue
                v = r2 * nc + c2
                crosses_river = river_mask[r, c] or river_mask[r2, c2]
                if crosses_river and r not in bridge_rows:
                    continue
                # drop some local streets randomly (irregular urban fabric)
                is_arterial = (dr == 0 and r in arterial_rows) or (dc == 0 and c in arterial_cols)
                if not is_arterial and not crosses_river and rng.uniform() < 0.18:
                    continue
                speed = 35.0 if is_arterial else cfg["network"]["default_speed_kmh"]
                if crosses_river:
                    speed = 30.0
                length = float(cs)
                G.add_edge(
                    u, v,
                    length=length,
                    speed_kmh=speed,
                    travel_time=length / 1000 / speed * 60,  # minutes
                    road_class="arterial" if is_arterial else ("bridge" if crosses_river else "local"),
                    cells=(u, v),
                )
    # keep the largest connected component
    largest = max(nx.connected_components(G), key=len)
    G = G.subgraph(largest).copy()

    # --- Facilities -------------------------------------------------------
    import pandas as pd

    land_cells = np.flatnonzero((~river_mask).ravel())
    land_cells = np.array([c for c in land_cells if c in G])
    # facilities biased towards higher, denser land
    weight = (pop.ravel()[land_cells] + 1) * (elev.ravel()[land_cells] ** 1.5)
    weight = weight / weight.sum()
    rows_out = []
    for ftype, n in (("hospital", d["n_hospitals"]), ("school", d["n_schools"]), ("emergency", d["n_emergency"])):
        chosen = rng.choice(land_cells, size=n, replace=False, p=weight)
        for cid in chosen:
            rows_out.append({"type": ftype, "cell_id": int(cid), "node": int(cid),
                             "x": G.nodes[cid]["x"], "y": G.nodes[cid]["y"]})
    fdf = pd.DataFrame(rows_out)
    facilities = gpd.GeoDataFrame(fdf, geometry=gpd.points_from_xy(fdf.x, fdf.y), crs=crs)

    # --- Attach cell attributes ------------------------------------------
    grid["elevation_m"] = elev.ravel()
    grid["slope_pct"] = slope.ravel()
    grid["dist_river_m"] = dist_river.ravel()
    grid["rainfall_mm"] = rainfall.ravel()
    grid["population"] = pop.ravel()
    grid["pop_density"] = pop_density.ravel()
    grid["deprivation"] = deprivation.ravel()
    grid["built_up"] = built_up.ravel()
    grid["is_river"] = river_mask.ravel()

    return DemoCity(
        grid=grid,
        sar_events=events,
        sar_reference=reference,
        sar_dry_stack=dry_stack,
        graph=G,
        facilities=facilities,
        meta={"synthetic": True, "seed": seed, "n_rows": nr, "n_cols": nc},
    )
