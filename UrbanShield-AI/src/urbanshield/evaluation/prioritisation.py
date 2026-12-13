"""Adaptation prioritisation: composite priority score and intervention ranking."""
from __future__ import annotations

import networkx as nx
import numpy as np
import pandas as pd

from ..accessibility.network import travel_time_to_nearest


def _minmax(s: pd.Series) -> pd.Series:
    rng = s.max() - s.min()
    return (s - s.min()) / rng if rng > 0 else s * 0.0


def priority_score(df: pd.DataFrame, weights: dict, model_prob: pd.Series | None = None) -> pd.Series:
    """Transparent weighted index (0-1) of where adaptation is most needed.

    Components (min-max normalised): flood exposure, access loss, population,
    deprivation. If ``model_prob`` is given, it is averaged in as an
    ML-informed vulnerability signal (equal weight to the index).
    """
    comp = {
        "flood_exposure": _minmax(df["flood_frequency"]),
        "access_loss": _minmax(df["access_loss"]),
        "population": _minmax(np.log1p(df["population"])),
        "deprivation": _minmax(df["deprivation"]),
    }
    total = sum(weights.values())
    score = sum(weights[k] / total * comp[k] for k in weights)
    if model_prob is not None:
        score = 0.5 * score + 0.5 * model_prob
    return score.clip(0, 1)


def _pop_weighted_time(G, facilities, cell_to_node, population, max_time, ftype="hospital"):
    nodes = facilities.loc[facilities["type"] == ftype, "node"].tolist()
    tt = travel_time_to_nearest(G, nodes)
    total, pop_total = 0.0, 0.0
    for cid, node in cell_to_node.items():
        p = population[cid]
        if p <= 0:
            continue
        total += p * min(tt.get(node, max_time), max_time)
        pop_total += p
    return total / pop_total if pop_total else np.nan


def rank_interventions(
    G_base: nx.Graph,
    flooded_edges: list,
    facilities: pd.DataFrame,
    cell_to_node: dict,
    population: np.ndarray,
    n_candidates: int = 25,
    max_time: float = 120.0,
    ftype: str = "hospital",
) -> pd.DataFrame:
    """Rank candidate road-protection interventions.

    Each candidate is a grid cell containing flooded road segments. The
    intervention 'protects' (raises / drains) every flooded edge in that
    cell. Benefit = reduction in population-weighted travel time to the
    nearest facility of ``ftype`` under the flood scenario.

    This is a what-if screening tool, not an engineering design.
    """
    flooded_set = set(map(tuple, flooded_edges))
    edges_by_cell: dict[int, list] = {}
    for u, v in flooded_set:
        for c in G_base[u][v].get("cells", ()):
            edges_by_cell.setdefault(int(c), []).append((u, v))

    G_flood = G_base.copy()
    G_flood.remove_edges_from(flooded_set)
    base_flood = _pop_weighted_time(G_flood, facilities, cell_to_node, population, max_time, ftype)

    # pre-select candidates by betweenness of flooded edges in the baseline network
    ebc = nx.edge_betweenness_centrality(G_base, k=min(300, len(G_base)), weight="travel_time", seed=42)
    cand_score = {c: sum(ebc.get((u, v), ebc.get((v, u), 0)) for u, v in es) for c, es in edges_by_cell.items()}
    candidates = sorted(cand_score, key=cand_score.get, reverse=True)[:n_candidates]

    rows = []
    for c in candidates:
        H = G_flood.copy()
        for u, v in edges_by_cell[c]:
            H.add_edge(u, v, **G_base[u][v])
        t = _pop_weighted_time(H, facilities, cell_to_node, population, max_time, ftype)
        rows.append({
            "cell_id": c,
            "n_edges_protected": len(edges_by_cell[c]),
            "pw_time_flood_min": base_flood,
            "pw_time_after_min": t,
            "benefit_min": base_flood - t,
        })
    out = pd.DataFrame(rows)
    if not out.empty:
        out["benefit_per_edge"] = out["benefit_min"] / out["n_edges_protected"]
        out = out.sort_values("benefit_min", ascending=False).reset_index(drop=True)
        out["rank"] = np.arange(1, len(out) + 1)
    return out
