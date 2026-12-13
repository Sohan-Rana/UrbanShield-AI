"""Integration test: the full demo pipeline runs and produces sane outputs."""
import json

import numpy as np

from urbanshield.config import load_config
from urbanshield.pipeline import run
from urbanshield.preprocessing.synthetic import generate_demo_city


def test_demo_city_is_reproducible():
    cfg = load_config()
    a = generate_demo_city(cfg)
    b = generate_demo_city(cfg)
    assert np.allclose(a.grid["elevation_m"], b.grid["elevation_m"])
    assert a.meta["synthetic"] is True
    assert set(a.facilities["type"]) == {"hospital", "school", "emergency"}


def test_pipeline_quick_run():
    res = run("demo", make_figures=False, quick=True)
    out = res["out"]
    m = json.loads((out / "metrics.json").read_text())
    assert m["synthetic"] is True
    e = m["exposure"]
    # flood scenario can only make access worse
    assert e["pw_hospital_time_flood_min"] >= e["pw_hospital_time_base_min"]
    assert 0 <= m["inequality"]["gini_access_loss_popweighted"] <= 1
    g = res["grid"]
    assert (g["access_loss"] >= 0).all()
    assert g["priority"].dropna().between(0, 1).all()
    for f in ["grid_results_wgs84.geojson", "cv_summary.csv", "shap_importance.csv", "report.md"]:
        assert (out / f).exists()
