"""Unit tests for UrbanShield AI core functions."""
import networkx as nx
import numpy as np
import pandas as pd
import pytest

from urbanshield.accessibility.network import (
    accessibility_table,
    flood_scenario_graph,
    travel_time_to_nearest,
)
from urbanshield.evaluation.inequality import concentration_index, gini
from urbanshield.evaluation.prioritisation import priority_score
from urbanshield.geospatial.flood import (
    agreement_metrics,
    detect_flood,
    flood_frequency,
    permanent_water_mask,
)
from urbanshield.modelling.features import build_target
from urbanshield.preprocessing.grid import block_ids, make_grid


# ---------------- flood ----------------
def test_detect_flood_requires_water_and_darkening():
    ref = np.array([[-8.0, -8.0, -22.0]])
    ev = np.array([[-20.0, -10.0, -22.0]])
    m = detect_flood(ev, ref, -18, -3)
    assert m.tolist() == [[True, False, False]]  # 3rd is water but did not darken


def test_detect_flood_excludes_permanent_water():
    ref = np.full((1, 2), -8.0)
    ev = np.full((1, 2), -21.0)
    pw = np.array([[True, False]])
    assert detect_flood(ev, ref, permanent_water=pw).tolist() == [[False, True]]


def test_detect_flood_shape_mismatch():
    with pytest.raises(ValueError):
        detect_flood(np.zeros((2, 2)), np.zeros((3, 3)))


def test_permanent_water_and_frequency():
    stack = np.array([[[-22, -8]], [[-22, -8]], [[-22, -20]]], dtype=float)
    assert permanent_water_mask(stack, -18, 0.8).tolist() == [[True, False]]
    masks = np.array([[[1, 0]], [[1, 1]]], dtype=bool)
    assert flood_frequency(masks).tolist() == [[1.0, 0.5]]


def test_agreement_metrics_perfect():
    m = np.array([[1, 0], [0, 1]], dtype=bool)
    r = agreement_metrics(m, m)
    assert r["f1"] == 1.0 and r["iou"] == 1.0 and r["kappa"] == 1.0


# ---------------- network ----------------
@pytest.fixture
def line_graph():
    # 0 - 1 - 2 - 3, each edge 1 minute; edge (1,2) touches cell 1 and 2
    G = nx.Graph()
    for i in range(4):
        G.add_node(i, x=i, y=0)
    for u, v in [(0, 1), (1, 2), (2, 3)]:
        G.add_edge(u, v, travel_time=1.0, length=100.0, cells=(u, v))
    return G


def test_travel_time_to_nearest(line_graph):
    tt = travel_time_to_nearest(line_graph, [0])
    assert tt == {0: 0, 1: 1.0, 2: 2.0, 3: 3.0}


def test_flood_scenario_removes_edges(line_graph):
    share = np.array([0, 0, 1.0, 0])  # cell 2 flooded -> edges (1,2) and (2,3) closed
    H, aff = flood_scenario_graph(line_graph, share, 0.3, 0.0)
    assert set(map(frozenset, aff)) == {frozenset((1, 2)), frozenset((2, 3))}
    assert H.number_of_edges() == 1


def test_flood_scenario_slows_edges(line_graph):
    share = np.array([0, 0, 1.0, 0])
    H, _ = flood_scenario_graph(line_graph, share, 0.3, 0.5)
    assert H[1][2]["travel_time"] == 2.0 and H[0][1]["travel_time"] == 1.0


def test_accessibility_table_loss_and_lost(line_graph):
    fac = pd.DataFrame({"type": ["hospital"], "node": [0]})
    share = np.array([0, 0, 1.0, 0])
    H, _ = flood_scenario_graph(line_graph, share, 0.3, 0.0)
    c2n = {i: i for i in range(4)}
    t = accessibility_table(line_graph, H, fac, c2n, 4, max_time=10)
    assert t["tt_base_hospital"].tolist() == [0, 1, 2, 3]
    assert t["lost_hospital"].tolist() == [False, False, True, True]
    assert t["loss_hospital"].tolist() == [0, 0, 8, 7]  # capped at max_time=10


# ---------------- inequality ----------------
def test_gini_bounds():
    assert gini([1, 1, 1, 1]) == pytest.approx(0.0)
    assert gini([0, 0, 0, 10]) == pytest.approx(0.75)


def test_concentration_index_sign():
    dep = np.arange(10)
    burden_on_poor = dep.astype(float)
    assert concentration_index(burden_on_poor, dep) > 0
    assert concentration_index(burden_on_poor[::-1], dep) < 0


# ---------------- modelling & priority ----------------
def test_build_target_quantile():
    s = pd.Series([0, 0, 0, 1, 2, 3, 4, 10])
    y = build_target(s, quantile=0.75)
    assert y.sum() == 2


def test_build_target_zero_quantile_uses_positive_loss():
    s = pd.Series([0, 0, 0, 0, 0, 0, 5, 7])
    y = build_target(s, quantile=0.75)
    assert y.tolist() == [0, 0, 0, 0, 0, 0, 1, 1]


def test_priority_score_range():
    df = pd.DataFrame({"flood_frequency": [0, .5, 1], "access_loss": [0, 10, 5],
                       "population": [10, 100, 1000], "deprivation": [.1, .5, .9]})
    s = priority_score(df, {"flood_exposure": .3, "access_loss": .35, "population": .2, "deprivation": .15})
    assert s.between(0, 1).all() and s.idxmax() in (1, 2)


def test_grid_and_blocks():
    g = make_grid(4, 5, 100, 0, 500, "EPSG:32646")
    assert len(g) == 20 and g.geometry.area.iloc[0] == pytest.approx(10000)
    b = block_ids(g["row"].values, g["col"].values, 2)
    assert len(np.unique(b)) == 6
