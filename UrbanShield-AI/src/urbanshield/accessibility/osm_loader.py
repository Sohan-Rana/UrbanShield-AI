"""Load a real road network and facilities from OpenStreetMap (optional).

Requires ``osmnx`` (``pip install osmnx``) and internet access. The output
follows the graph convention used in :mod:`urbanshield.accessibility.network`.

OSM completeness in Dhaka is uneven. Always report the number of features
retrieved and compare with an independent list (e.g. DGHS hospital registry)
before drawing conclusions — see ``research/data_inventory.md``.
"""
from __future__ import annotations

import geopandas as gpd
import networkx as nx
import numpy as np

FACILITY_TAGS = {
    "hospital": {"amenity": ["hospital", "clinic"]},
    "school": {"amenity": ["school", "college"]},
    "emergency": {"amenity": ["fire_station", "police"]},
}

# Typical urban speeds (km/h) by OSM highway class — tune in sensitivity analysis.
DEFAULT_SPEEDS = {
    "motorway": 50, "trunk": 40, "primary": 30, "secondary": 25,
    "tertiary": 20, "residential": 15, "unclassified": 15, "service": 10,
}


def _ox():
    try:
        import osmnx as ox  # type: ignore
    except ImportError as exc:  # pragma: no cover
        raise ImportError("Install osmnx: pip install osmnx") from exc
    return ox


def load_road_graph(bbox, crs_projected: str) -> nx.Graph:
    """Download the drivable network for a (W, S, E, N) bbox and project it."""
    ox = _ox()
    G = ox.graph_from_bbox(bbox=tuple(bbox), network_type="drive", simplify=True)
    G = ox.add_edge_speeds(G, hwy_speeds=DEFAULT_SPEEDS)
    G = ox.add_edge_travel_times(G)
    G = ox.project_graph(G, to_crs=crs_projected)
    U = nx.Graph()
    for n, d in G.nodes(data=True):
        U.add_node(n, x=d["x"], y=d["y"])
    for u, v, d in G.edges(data=True):
        tt = d.get("travel_time", 60) / 60.0  # seconds -> minutes
        if U.has_edge(u, v) and U[u][v]["travel_time"] <= tt:
            continue
        U.add_edge(u, v, travel_time=tt, length=d.get("length", 0.0),
                   road_class=str(d.get("highway", "")))
    return U


def load_facilities(bbox, crs_projected: str) -> gpd.GeoDataFrame:
    ox = _ox()
    frames = []
    for ftype, tags in FACILITY_TAGS.items():
        gdf = ox.features_from_bbox(bbox=tuple(bbox), tags=tags)
        if gdf.empty:
            continue
        gdf = gdf.to_crs(crs_projected)
        gdf["geometry"] = gdf.geometry.representative_point()
        gdf["type"] = ftype
        frames.append(gdf[["type", "geometry"]].reset_index(drop=True))
    import pandas as pd

    return gpd.GeoDataFrame(pd.concat(frames, ignore_index=True), crs=crs_projected)


def attach_to_grid(G: nx.Graph, grid: gpd.GeoDataFrame, facilities: gpd.GeoDataFrame):
    """Tag edges with the grid cells they touch, snap facilities and cells to nodes.

    Returns (G, facilities_with_node, cell_to_node).
    """
    from shapely.geometry import LineString

    nodes = np.array([[d["x"], d["y"]] for _, d in G.nodes(data=True)])
    node_ids = np.array(list(G.nodes()))
    from scipy.spatial import cKDTree

    tree = cKDTree(nodes)
    edges = [(u, v) for u, v in G.edges()]
    lines = gpd.GeoDataFrame(
        {"u": [e[0] for e in edges], "v": [e[1] for e in edges]},
        geometry=[LineString([(G.nodes[u]["x"], G.nodes[u]["y"]), (G.nodes[v]["x"], G.nodes[v]["y"])])
                  for u, v in edges],
        crs=grid.crs,
    )
    joined = gpd.sjoin(lines, grid[["cell_id", "geometry"]], predicate="intersects", how="left")
    cells_by_edge = joined.groupby(["u", "v"])["cell_id"].apply(lambda s: tuple(int(c) for c in s.dropna()))
    for (u, v), cells in cells_by_edge.items():
        G[u][v]["cells"] = cells

    cent = np.c_[grid.geometry.centroid.x, grid.geometry.centroid.y]
    _, idx = tree.query(cent)
    cell_to_node = {int(c): node_ids[i] for c, i in zip(grid["cell_id"], idx)}

    fx = np.c_[facilities.geometry.x, facilities.geometry.y]
    _, fidx = tree.query(fx)
    facilities = facilities.copy()
    facilities["node"] = node_ids[fidx]
    return G, facilities, cell_to_node
