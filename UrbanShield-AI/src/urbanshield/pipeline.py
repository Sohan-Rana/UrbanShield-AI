"""End-to-end UrbanShield AI pipeline.

Usage
-----
    python -m urbanshield.pipeline --mode demo          # synthetic demo city
    python -m urbanshield.pipeline --mode real          # prepared real data (see docs/real_data.md)

Outputs go to ``outputs/<mode>/``.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

from .accessibility.network import (
    accessibility_table,
    flood_scenario_graph,
    graph_metrics_per_cell,
    road_density_per_cell,
)
from .config import REPO_ROOT, load_config, output_dir
from .evaluation.inequality import concentration_index, gini, group_comparison
from .evaluation.prioritisation import priority_score, rank_interventions
from .evaluation.sensitivity import edge_threshold_sensitivity, threshold_flood_sensitivity
from .evaluation.spatial_stats import global_morans_i, local_morans_i
from .geospatial.flood import flood_inventory
from .modelling.features import FEATURES, build_target
from .modelling.train import (
    fit_final_model,
    make_models,
    shap_importance,
    spatial_cv_evaluate,
    summarise_cv,
)
from .preprocessing.grid import block_ids


def log(msg: str) -> None:
    print(f"[UrbanShield] {msg}", flush=True)


# --------------------------------------------------------------------------
# Input loading
# --------------------------------------------------------------------------
def load_inputs(cfg: dict, mode: str) -> dict:
    if mode == "demo":
        from .preprocessing.synthetic import generate_demo_city

        city = generate_demo_city(cfg)
        cell_to_node = {int(c): int(c) for c in city.grid["cell_id"] if int(c) in city.graph}
        return {
            "grid": city.grid,
            "events": city.sar_events,
            "reference": city.sar_reference,
            "dry_stack": city.sar_dry_stack,
            "graph": city.graph,
            "facilities": city.facilities,
            "cell_to_node": cell_to_node,
            "synthetic": True,
        }
    if mode == "real":
        return load_real_inputs(cfg)
    raise ValueError(f"unknown mode: {mode}")


def load_real_inputs(cfg: dict) -> dict:
    """Load prepared real inputs from ``data/processed`` (format in docs/real_data.md)."""
    p = REPO_ROOT / "data" / "processed"
    required = ["grid.gpkg", "sar_events.npy", "sar_reference.npy", "sar_dry_stack.npy"]
    missing = [f for f in required if not (p / f).exists()]
    if missing:
        raise FileNotFoundError(
            "Real-data mode needs prepared inputs in data/processed/: "
            + ", ".join(missing)
            + ". Follow docs/real_data.md (GEE export + OSM download) first, "
            "or run with --mode demo."
        )
    from .accessibility.osm_loader import attach_to_grid, load_facilities, load_road_graph

    grid = gpd.read_file(p / "grid.gpkg")
    bbox = cfg["study_area"]["bbox"]
    crs = cfg["study_area"]["crs_projected"]
    G = load_road_graph(bbox, crs)
    fac = load_facilities(bbox, crs)
    G, fac, cell_to_node = attach_to_grid(G, grid, fac)
    return {
        "grid": grid,
        "events": np.load(p / "sar_events.npy"),
        "reference": np.load(p / "sar_reference.npy"),
        "dry_stack": np.load(p / "sar_dry_stack.npy"),
        "graph": G,
        "facilities": fac,
        "cell_to_node": cell_to_node,
        "synthetic": False,
    }


# --------------------------------------------------------------------------
# Pipeline
# --------------------------------------------------------------------------
def run(mode: str = "demo", config_path: str | None = None, make_figures: bool = True,
        quick: bool = False) -> dict:
    t0 = time.time()
    cfg = load_config(config_path)
    seed = cfg["project"]["random_seed"]
    out = output_dir(cfg, f"{mode}_quick" if quick else mode)
    inp = load_inputs(cfg, mode)
    grid: gpd.GeoDataFrame = inp["grid"].copy()
    G = inp["graph"]
    fac = inp["facilities"]
    c2n = inp["cell_to_node"]
    n_cells = len(grid)
    cs = cfg["grid"]["cell_size_m"]
    log(f"mode={mode} cells={n_cells} nodes={G.number_of_nodes()} edges={G.number_of_edges()} "
        f"facilities={len(fac)}")

    # ---- Phase C: flood inventory --------------------------------------
    inv = flood_inventory(inp["events"], inp["reference"], inp["dry_stack"], cfg["flood"])
    grid["permanent_water"] = inv["permanent_water"].ravel()
    grid["flood_frequency"] = inv["frequency"].ravel()
    grid["flooded_worst"] = inv["masks"][inv["worst_event"]].ravel()
    log(f"flood inventory: {len(inv['masks'])} events, worst={inv['worst_event']}, "
        f"extent cells={inv['extent_cells'].tolist()}")

    # ---- Phase D: accessibility per event ------------------------------
    ncfg = cfg["network"]
    max_t = ncfg["max_travel_time_min"]
    per_event_loss = []
    worst_tbl, worst_affected = None, None
    for i, mask in enumerate(inv["masks"]):
        H, affected = flood_scenario_graph(G, mask.ravel().astype(float), cfg["flood"]["edge_flood_share"],
                                           ncfg["flooded_speed_factor"])
        tbl = accessibility_table(G, H, fac, c2n, n_cells, max_t)
        per_event_loss.append(tbl["access_loss"].values)
        if i == inv["worst_event"]:
            worst_tbl, worst_affected = tbl, affected
    per_event_loss = np.vstack(per_event_loss)
    grid = grid.merge(worst_tbl, on="cell_id")
    grid["access_loss_worst"] = grid["access_loss"]
    grid["access_loss"] = per_event_loss.mean(axis=0)  # expected loss across events
    grid["access_loss_std"] = per_event_loss.std(axis=0)
    log(f"accessibility: worst event closed {len(worst_affected)} road segments")

    # network structure features
    gm = graph_metrics_per_cell(G, c2n, n_cells, k_sample=300, seed=seed)
    grid = grid.merge(gm, on="cell_id")
    grid["road_density"] = road_density_per_cell(G, n_cells, (cs / 1000) ** 2)

    # ---- Phase E: ML + SHAP --------------------------------------------
    mcfg = cfg["modelling"]
    land = grid[~grid["is_river"].astype(bool) & ~grid["permanent_water"].astype(bool)
                & (grid["population"] > 0)].copy() if "is_river" in grid else grid.copy()
    X = land[FEATURES].astype(float)
    y = build_target(land["access_loss"], land["any_lost"], mcfg["target_quantile"])
    groups = block_ids(land["row"].values, land["col"].values, mcfg["spatial_block_size_cells"])
    models = make_models(seed, mcfg["models"])
    if quick:
        models = {k: v for k, v in models.items() if k != "xgboost"}
    cv = spatial_cv_evaluate(X, y, groups, models, mcfg["n_folds"], seed)
    cv_sum = summarise_cv(cv)
    spatial = cv_sum[cv_sum["cv"] == "spatial_block"].sort_values("roc_auc_mean", ascending=False)
    best_name = spatial.iloc[0]["model"]
    log(f"positives={int(y.sum())}/{len(y)}; best model (spatial CV ROC-AUC) = {best_name}")
    best = fit_final_model(X, y, models[best_name])
    # explain a tree model when available (richer, non-linear); else the best model
    explain_name = best_name if best_name != "logistic_regression" else (
        "random_forest" if "random_forest" in models else best_name)
    explain_model = best if explain_name == best_name else fit_final_model(X, y, models[explain_name])
    shap_imp, shap_vals, shap_X = shap_importance(explain_model, X, seed=seed)
    land["vuln_prob"] = best.predict_proba(X)[:, 1]
    land["vuln_label"] = y.values
    grid = grid.merge(land[["cell_id", "vuln_prob", "vuln_label"]], on="cell_id", how="left")

    # ---- Phase F: spatial statistics & inequality ----------------------
    gland = grid.loc[grid["cell_id"].isin(land["cell_id"])].reset_index(drop=True)
    moran = global_morans_i(gland, "access_loss", permutations=199 if quick else 999, seed=seed)
    gland["lisa"] = local_morans_i(gland, "access_loss", permutations=199 if quick else 999, seed=seed)
    grid = grid.merge(gland[["cell_id", "lisa"]], on="cell_id", how="left")
    grid["lisa"] = grid["lisa"].fillna("excluded")
    ineq = {
        "gini_access_loss_popweighted": gini(gland["access_loss"], gland["population"]),
        "gini_baseline_hospital_time": gini(gland["tt_base_hospital"], gland["population"]),
        "gini_flood_hospital_time": gini(gland["tt_flood_hospital"], gland["population"]),
        "concentration_index_loss_by_deprivation": concentration_index(
            gland["access_loss"], gland["deprivation"], gland["population"]),
    }
    quint = group_comparison(gland, "access_loss", "deprivation", "population")
    pop = grid["population"].values
    exposure = {
        "population_total": float(pop.sum()),
        "population_in_flooded_cells_worst": float(pop[grid["flooded_worst"].values].sum()),
        "population_lost_hospital_access_worst": float(pop[grid["lost_hospital"].values].sum()),
        "population_lost_any_access_worst": float(pop[grid["any_lost"].values].sum()),
        "pw_hospital_time_base_min": float(np.average(grid["tt_base_hospital"], weights=pop + 1e-9)),
        "pw_hospital_time_flood_min": float(np.average(grid["tt_flood_hospital"], weights=pop + 1e-9)),
    }
    # people outside the flood but cut off = indirect impact (core idea of the project)
    indirect = (~grid["flooded_worst"].values) & grid["any_lost"].values
    exposure["population_cut_off_but_not_flooded_worst"] = float(pop[indirect].sum())

    # ---- Phase G: prioritisation ---------------------------------------
    pcfg = cfg["prioritisation"]
    gp = grid.loc[grid["cell_id"].isin(land["cell_id"])].copy()
    gp["priority"] = priority_score(gp, pcfg["weights"], gp["vuln_prob"])
    grid = grid.merge(gp[["cell_id", "priority"]], on="cell_id", how="left")
    interventions = rank_interventions(
        G, worst_affected, fac, c2n, pop,
        n_candidates=10 if quick else pcfg["n_candidate_interventions"], max_time=max_t,
    )

    # ---- Phase H: sensitivity ------------------------------------------
    # Design-flood sensitivity: a road is closed if its cell flooded in >= X share of events
    sens_edges = edge_threshold_sensitivity(
        G, inv["frequency"].ravel(), fac, c2n, n_cells, pop,
        thresholds=(0.25,) if quick else (0.125, 0.25, 0.5),
        speed_factors=(0.0,) if quick else (0.0, 0.25, 0.5), max_time=max_t,
    )
    sens_sar = threshold_flood_sensitivity(inp["events"], inp["reference"], inv["permanent_water"])

    # ---- Save ------------------------------------------------------------
    grid_out = grid.copy()
    for c in grid_out.columns:
        if grid_out[c].dtype == bool:
            grid_out[c] = grid_out[c].astype(int)
    grid_out.to_file(out / "grid_results.geojson", driver="GeoJSON")
    grid_out.to_crs(cfg["study_area"]["crs_geographic"]).to_file(out / "grid_results_wgs84.geojson",
                                                                 driver="GeoJSON")
    fac.to_crs(cfg["study_area"]["crs_geographic"]).to_file(out / "facilities_wgs84.geojson", driver="GeoJSON")
    _save_edges(G, worst_affected, cfg, out)
    cv.to_csv(out / "cv_folds.csv", index=False)
    cv_sum.to_csv(out / "cv_summary.csv", index=False)
    shap_imp.to_csv(out / "shap_importance.csv", index=False)
    quint.to_csv(out / "deprivation_quintiles.csv", index=False)
    interventions.to_csv(out / "interventions.csv", index=False)
    sens_edges.to_csv(out / "sensitivity_network.csv", index=False)
    sens_sar.to_csv(out / "sensitivity_sar.csv", index=False)

    metrics = {
        "mode": mode,
        "synthetic": bool(inp["synthetic"]),
        "n_cells": n_cells,
        "n_modelled_cells": len(land),
        "n_events": len(inv["masks"]),
        "worst_event": inv["worst_event"],
        "flood_extent_cells_per_event": inv["extent_cells"].tolist(),
        "edges_closed_worst": len(worst_affected),
        "exposure": exposure,
        "inequality": ineq,
        "morans_i_access_loss": moran,
        "lisa_counts": grid["lisa"].value_counts().to_dict(),
        "best_model": best_name,
        "explained_model": explain_name,
        "positive_rate": float(y.mean()),
        "runtime_s": round(time.time() - t0, 1),
    }
    with open(out / "metrics.json", "w", encoding="utf-8") as fh:
        json.dump(metrics, fh, indent=2, default=float)

    if make_figures:
        from .visualisation import make_all_figures

        make_all_figures(grid, fac, cv_sum, shap_imp, shap_vals, shap_X, interventions, out / "figures",
                         synthetic=inp["synthetic"])
    _write_report(metrics, cv_sum, shap_imp, quint, interventions, sens_edges, out, pcfg["top_k_report"])
    log(f"done in {metrics['runtime_s']} s -> {out}")
    return {"grid": grid, "metrics": metrics, "cv_summary": cv_sum, "shap": shap_imp,
            "interventions": interventions, "out": out}


def _save_edges(G, affected, cfg, out: Path) -> None:
    from shapely.geometry import LineString

    aff = set(map(tuple, affected)) | {(v, u) for u, v in affected}
    rows = []
    for u, v, d in G.edges(data=True):
        rows.append({
            "road_class": d.get("road_class", ""),
            "travel_time": d.get("travel_time", np.nan),
            "flooded_worst": int((u, v) in aff),
            "geometry": LineString([(G.nodes[u]["x"], G.nodes[u]["y"]), (G.nodes[v]["x"], G.nodes[v]["y"])]),
        })
    gdf = gpd.GeoDataFrame(rows, crs=cfg["study_area"]["crs_projected"])
    gdf.to_crs(cfg["study_area"]["crs_geographic"]).to_file(out / "roads_wgs84.geojson", driver="GeoJSON")


def _md_table(df: pd.DataFrame, floatfmt: str = "{:.3f}") -> str:
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for i in range(len(df)):
        vals = []
        for c in cols:
            v = df[c].iloc[i]
            if isinstance(v, (float, np.floating)):
                vals.append(floatfmt.format(v) if abs(v) < 1e5 else f"{v:,.0f}")
            else:
                vals.append(str(v))
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)


def _write_report(metrics, cv_sum, shap_imp, quint, interventions, sens, out: Path, top_k: int) -> None:
    e, q = metrics["exposure"], metrics["inequality"]
    banner = ("> **SYNTHETIC DEMO.** These numbers come from a generated test city. They verify that the "
              "pipeline works; they are **not** findings about Dhaka and must not be cited as such.\n\n"
              if metrics["synthetic"] else "")
    cvs = cv_sum[["cv", "model", "roc_auc_mean", "roc_auc_std", "f1_mean", "pr_auc_mean"]]
    txt = f"""# UrbanShield AI — Run Report ({metrics['mode']})

{banner}## 1. Flood inventory
- Events processed: **{metrics['n_events']}** (worst event index: {metrics['worst_event']})
- Flood extent per event (cells): {metrics['flood_extent_cells_per_event']}
- Road segments closed in worst event: **{metrics['edges_closed_worst']}**

## 2. Exposure and accessibility (worst event)
| Indicator | Value |
|---|---|
| Total population | {e['population_total']:,.0f} |
| Population in flooded cells | {e['population_in_flooded_cells_worst']:,.0f} |
| Population that lost hospital access | {e['population_lost_hospital_access_worst']:,.0f} |
| Population that lost access to ≥1 service | {e['population_lost_any_access_worst']:,.0f} |
| **Cut off but NOT flooded (indirect impact)** | **{e['population_cut_off_but_not_flooded_worst']:,.0f}** |
| Pop-weighted time to hospital, baseline (min) | {e['pw_hospital_time_base_min']:.2f} |
| Pop-weighted time to hospital, flood (min) | {e['pw_hospital_time_flood_min']:.2f} |

## 3. Model comparison (spatial block CV vs random CV)
{_md_table(cvs)}

Best model under spatial CV: **{metrics['best_model']}**. Positive rate: {metrics['positive_rate']:.2%}.
Random CV is shown only to expose optimism from spatial autocorrelation.

## 4. SHAP feature importance ({metrics['explained_model']})
{_md_table(shap_imp.head(10))}

## 5. Spatial clustering and inequality
- Global Moran's I (expected access loss): **{metrics['morans_i_access_loss']['I']:.3f}**
  (p = {metrics['morans_i_access_loss']['p_sim']:.3f})
- LISA clusters: {metrics['lisa_counts']}
- Pop-weighted Gini of access loss: {q['gini_access_loss_popweighted']:.3f}
- Gini of hospital travel time: baseline {q['gini_baseline_hospital_time']:.3f} → flood {q['gini_flood_hospital_time']:.3f}
- Concentration index of loss by deprivation: {q['concentration_index_loss_by_deprivation']:.3f}
  (positive = burden concentrated in more deprived cells)

### Access loss by deprivation quintile (Q5 = most deprived)
{_md_table(quint)}

## 6. Top {top_k} road-protection interventions (hospital access)
{_md_table(interventions.head(top_k)) if not interventions.empty else '_No flooded edges._'}

## 7. Sensitivity (network assumptions)
`edge_flood_share` = minimum share of historical events in which a road's cell flooded for the road to be treated as flooded (design-flood definition); `flooded_speed_factor` = 0 closes flooded roads, >0 slows them.

{_md_table(sens)}

_Runtime: {metrics['runtime_s']} s_
"""
    (out / "report.md").write_text(txt, encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description="Run the UrbanShield AI pipeline")
    ap.add_argument("--mode", choices=["demo", "real"], default="demo")
    ap.add_argument("--config", default=None)
    ap.add_argument("--no-figures", action="store_true")
    ap.add_argument("--quick", action="store_true", help="faster run (fewer permutations/candidates)")
    a = ap.parse_args()
    run(a.mode, a.config, make_figures=not a.no_figures, quick=a.quick)


if __name__ == "__main__":
    main()
