"""Preliminary scenario: what if roads near news-reported waterlogging spots were closed?

This is a SCENARIO, not an observation of closed roads. Roads within a radius of each
reported spot are removed from the OpenStreetMap network and travel times from every
grid cell to the nearest facility are compared with the normal network.

Needs: data/processed/grid.gpkg            (python scripts/prepare_real_from_gee.py)
       data/raw/osm_roads.graphml          (python scripts/download_osm.py)
       data/raw/osm_facilities.gpkg
       research/waterlogging_spots_geocoded.csv
       research/spot_overrides.csv         (optional: spot_id,lat,lon,note)

Writes: outputs/real/hotspot_access.csv, outputs/real/hotspot_access_map.png

Usage:  python scripts/run_hotspot_access.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import geopandas as gpd
import networkx as nx
import numpy as np
import pandas as pd
from shapely import STRtree
from shapely.geometry import LineString

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from urbanshield.accessibility.network import travel_time_to_nearest
from urbanshield.accessibility.osm_loader import attach_to_grid
from urbanshield.config import load_config

# Geocoder results that look wrong by hand inspection; left out until corrected in spot_overrides.csv.
SUSPECT = {"s002", "s009", "s013", "s016"}
RADII_M = (100, 250)
DELAY_MIN = 5.0


def need(path: Path, hint: str) -> Path:
    if not path.exists():
        sys.exit(f"Missing {path}\nFirst run: {hint}")
    return path


def load_spots(crs: str) -> gpd.GeoDataFrame:
    s = pd.read_csv(ROOT / "research" / "waterlogging_spots_geocoded.csv")
    s["trusted"] = s["status"].isin(["ok", "override"])
    over_path = ROOT / "research" / "spot_overrides.csv"
    fixed = set()
    if over_path.exists():
        for o in pd.read_csv(over_path).itertuples():
            m = s["spot_id"] == o.spot_id
            s.loc[m, ["lat", "lon"]] = [o.lat, o.lon]
            s.loc[m, "trusted"] = True
            fixed.add(o.spot_id)
    dropped = sorted(SUSPECT - fixed)
    if dropped:
        print(f"Left out (suspected wrong location, not yet corrected): {', '.join(dropped)}")
    s = s[~s["spot_id"].isin(dropped)].dropna(subset=["lat", "lon"])
    return gpd.GeoDataFrame(s, geometry=gpd.points_from_xy(s["lon"], s["lat"]), crs="EPSG:4326").to_crs(crs)


def main():
    crs = load_config()["study_area"]["crs_projected"]
    grid = gpd.read_file(need(ROOT / "data" / "processed" / "grid.gpkg", "python scripts/prepare_real_from_gee.py"))
    raw = ROOT / "data" / "raw"
    G = nx.read_graphml(need(raw / "osm_roads.graphml", "python scripts/download_osm.py"))
    fac = gpd.read_file(need(raw / "osm_facilities.gpkg", "python scripts/download_osm.py"))

    # keep the main connected network so that nothing is "unreachable" before any closure
    G = G.subgraph(max(nx.connected_components(G), key=len)).copy()
    G, fac, cell_to_node = attach_to_grid(G, grid, fac)

    land = grid[~grid["is_river"].astype(bool) & (grid["population"] > 0)]
    cells = land["cell_id"].astype(int).to_numpy()
    pop = land["population"].to_numpy(dtype=float)
    origins = [cell_to_node[c] for c in cells]

    edges = list(G.edges())
    tree = STRtree([LineString([(G.nodes[u]["x"], G.nodes[u]["y"]), (G.nodes[v]["x"], G.nodes[v]["y"])])
                    for u, v in edges])
    spots = load_spots(crs)
    line_like = spots["granularity"].isin(["road", "junction"])
    scenarios = {
        "A_trusted_roads": spots[line_like & spots["trusted"]],
        "B_all_roads": spots[line_like],
        "C_all_spots": spots,
    }
    types = sorted(fac["type"].unique())

    def times(graph, ftype):
        t = travel_time_to_nearest(graph, fac.loc[fac["type"] == ftype, "node"].tolist())
        return np.array([t.get(n, np.inf) for n in origins])

    base = {t: times(G, t) for t in types}
    total = pop.sum()
    print(f"\nPopulation analysed: {total:,.0f} in {len(cells):,} cells")
    for t in types:
        ok = np.isfinite(base[t])
        print(f"Normal travel time to nearest {t}: {np.average(base[t][ok], weights=pop[ok]):.1f} min (pop-weighted)")

    rows, map_delay = [], None
    for name, sel in scenarios.items():
        for radius in RADII_M:
            hit = tree.query(sel.geometry.values, predicate="dwithin", distance=radius)[1]
            closed = [edges[i] for i in np.unique(hit)]
            H = G.copy()
            H.remove_edges_from(closed)
            for t in types:
                after = times(H, t)
                reach = np.isfinite(base[t]) & np.isfinite(after)
                delay = np.where(reach, after - base[t], np.nan)
                cut = np.isfinite(base[t]) & ~np.isfinite(after)
                slow = reach & (np.nan_to_num(delay) >= DELAY_MIN)
                rows.append({
                    "scenario": name, "radius_m": radius, "facility": t, "spots": len(sel),
                    "roads_closed": len(closed),
                    "pop_delayed_5min": round(pop[slow].sum()),
                    "pop_cut_off": round(pop[cut].sum()),
                    "mean_delay_min": round(float(np.average(delay[reach], weights=pop[reach])), 2),
                })
                if name == "A_trusted_roads" and radius == RADII_M[-1] and t == "hospital":
                    map_delay, map_cut, map_spots = delay, cut, sel

    res = pd.DataFrame(rows)
    out = ROOT / "outputs" / "real"
    out.mkdir(parents=True, exist_ok=True)
    res.to_csv(out / "hotspot_access.csv", index=False)
    print("\n" + res.to_string(index=False))

    if map_delay is not None:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots(figsize=(9, 11))
        grid.plot(ax=ax, color="#eeeeee")
        m = land.assign(delay=map_delay)
        m.plot(ax=ax, column="delay", cmap="YlOrRd", legend=True,
               legend_kwds={"label": "extra minutes to hospital/clinic", "shrink": 0.6})
        if map_cut.any():
            land[map_cut].plot(ax=ax, color="black")
        map_spots.plot(ax=ax, color="blue", markersize=20)
        ax.set_title("Scenario A, 250 m closures (blue: reported spots, black: cut off)")
        ax.axis("off")
        fig.savefig(out / "hotspot_access_map.png", dpi=130, bbox_inches="tight")
    print(f"\nSaved to {out}")
    print("Preliminary scenario from one event and news reports. Not a measurement of real closures.")


if __name__ == "__main__":
    main()
