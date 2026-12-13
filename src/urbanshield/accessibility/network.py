"""Road-network accessibility modelling (baseline vs. flood scenarios).

The graph convention: undirected ``networkx.Graph`` whose edges carry
``travel_time`` (minutes) and a ``cells`` tuple with the grid cells the edge
touches. Each grid cell is linked to one network node via ``cell_to_node``.
For OSM data, :mod:`urbanshield.accessibility.osm_loader` builds a graph in
this format.
"""
from __future__ import annotations

from collections.abc import Iterable

import networkx as nx
import numpy as np
import pandas as pd


def travel_time_to_nearest(G: nx.Graph, sources: Iterable, weight: str = "travel_time") -> dict:
    """Shortest travel time from every node to its nearest source node.

    Uses multi-source Dijkstra, i.e. one run for all facilities of a type.
    Nodes that cannot reach any source are absent from the result.
    """
    sources = [s for s in sources if s in G]
    if not sources:
        return {}
    return nx.multi_source_dijkstra_path_length(G, sources, weight=weight)


def flood_scenario_graph(
    G: nx.Graph,
    cell_flood_share: np.ndarray,
    edge_flood_share: float = 0.3,
    flooded_speed_factor: float = 0.0,
) -> tuple[nx.Graph, list]:
    """Copy of ``G`` with flooded edges removed (factor 0) or slowed (0<factor<1).

    An edge is flooded if any cell it touches has a flooded share >= threshold.
    Returns the new graph and the list of affected edges.
    """
    H = G.copy()
    share = np.asarray(cell_flood_share, dtype=float)
    affected = []
    for u, v, data in G.edges(data=True):
        cells = data.get("cells", ())
        if any(share[c] >= edge_flood_share for c in cells):
            affected.append((u, v))
    if flooded_speed_factor <= 0:
        H.remove_edges_from(affected)
    else:
        for u, v in affected:
            H[u][v]["travel_time"] = G[u][v]["travel_time"] / flooded_speed_factor
    return H, affected


def accessibility_table(
    G_base: nx.Graph,
    G_flood: nx.Graph,
    facilities: pd.DataFrame,
    cell_to_node: dict,
    n_cells: int,
    max_time: float = 120.0,
) -> pd.DataFrame:
    """Per-cell baseline and flood travel times for each facility type.

    Columns: ``tt_base_<type>``, ``tt_flood_<type>``, ``loss_<type>``,
    ``lost_<type>`` (became unreachable), plus aggregate ``access_loss``
    (mean loss across types) and ``any_lost``.
    """
    out = pd.DataFrame({"cell_id": np.arange(n_cells)})
    types = sorted(facilities["type"].unique())
    for ftype in types:
        nodes = facilities.loc[facilities["type"] == ftype, "node"].tolist()
        tb = travel_time_to_nearest(G_base, nodes)
        # flood scenario: facilities located on nodes that are isolated still count as sources
        tf = travel_time_to_nearest(G_flood, nodes)
        base = np.full(n_cells, np.nan)
        flood = np.full(n_cells, np.nan)
        for cid, node in cell_to_node.items():
            if node in tb:
                base[cid] = tb[node]
            if node in tf:
                flood[cid] = tf[node]
        lost = np.isfinite(base) & ~np.isfinite(flood)
        flood_capped = np.where(np.isfinite(flood), np.minimum(flood, max_time), max_time)
        base_capped = np.where(np.isfinite(base), np.minimum(base, max_time), max_time)
        out[f"tt_base_{ftype}"] = base_capped
        out[f"tt_flood_{ftype}"] = flood_capped
        out[f"loss_{ftype}"] = np.clip(flood_capped - base_capped, 0, None)
        out[f"lost_{ftype}"] = lost
    loss_cols = [f"loss_{t}" for t in types]
    out["access_loss"] = out[loss_cols].mean(axis=1)
    out["any_lost"] = out[[f"lost_{t}" for t in types]].any(axis=1)
    return out


def graph_metrics_per_cell(G: nx.Graph, cell_to_node: dict, n_cells: int, k_sample: int | None = 300,
                           seed: int = 42) -> pd.DataFrame:
    """Network-structure features per cell: node degree and (approximate)
    betweenness centrality of the cell's node."""
    bc = nx.betweenness_centrality(G, k=min(k_sample, len(G)) if k_sample else None,
                                   weight="travel_time", seed=seed)
    deg = dict(G.degree())
    degree = np.zeros(n_cells)
    betw = np.zeros(n_cells)
    for cid, node in cell_to_node.items():
        degree[cid] = deg.get(node, 0)
        betw[cid] = bc.get(node, 0.0)
    return pd.DataFrame({"cell_id": np.arange(n_cells), "node_degree": degree, "betweenness": betw})


def road_density_per_cell(G: nx.Graph, n_cells: int, cell_area_km2: float) -> np.ndarray:
    """Road length (km) per km² attributed to the cells each edge touches."""
    dens = np.zeros(n_cells)
    for _, _, d in G.edges(data=True):
        cells = d.get("cells", ())
        if not cells:
            continue
        share = d.get("length", 0.0) / 1000 / len(cells)
        for c in cells:
            dens[c] += share
    return dens / cell_area_km2
