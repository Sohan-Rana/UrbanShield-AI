# Methodology

This document describes the methods implemented in `src/urbanshield/`. Each section maps to code so the paper's method section and the repository stay consistent.

## 1. Study design

- **Unit of analysis:** regular square grid (default 250 m; tested in sensitivity analysis). Ward-level aggregation for reporting.
- **Scenarios:** baseline (normal) vs flood scenario per historical event; expected loss = mean over events; worst event reported separately.
- **Outcomes:** travel time to nearest hospital, school, emergency facility; access loss; loss of reachability.

## 2. Flood mapping (RQ1) — `geospatial/flood.py`, `geospatial/gee_flood.py`

1. Sentinel-1 GRD IW, VV, speckle-filtered (focal median), in dB.
2. Dry-season reference = median of Jan–Mar scenes.
3. Flood pixel: `VV_event < T_water` **and** `VV_event − VV_ref < T_change` (defaults −18 dB, −3 dB).
4. Permanent water removed (JRC GSW occurrence ≥ 80 % or dry-season water frequency ≥ 0.8).
5. Flood frequency = share of events flooded.
6. **Validation:** independent reference (optical NDWI, digitised reports) → precision, recall, F1, IoU, Cohen's κ (`agreement_metrics`).
7. **Sensitivity:** extent vs `T_water` ∈ {−20 … −16} dB.

## 3. Accessibility modelling (RQ2) — `accessibility/network.py`

1. Drivable OSM network, speeds by road class, travel time per edge (minutes).
2. Edges tagged with the grid cells they intersect; each cell linked to its nearest node.
3. **Baseline:** multi-source Dijkstra from all facilities of a type → time to nearest facility.
4. **Flood scenario:** an edge is flooded if any touched cell has flood share ≥ threshold; flooded edges are removed (factor 0) or slowed (factor 0.25 / 0.5).
5. **Access loss** = `min(T_flood, T_max) − min(T_base, T_max)`, with `T_max` = 120 min for unreachable.
6. **Indirect impact** = population cut off from ≥1 service while living in a non-flooded cell.

## 4. Vulnerability modelling (RQ4, RQ5) — `modelling/`

- **Target:** high accessibility vulnerability = expected loss ≥ 75th percentile **or** lost access in the worst event.
- **Features (pre-flood only, to avoid leakage):** elevation, slope, distance to river, rainfall, SAR flood frequency, population density, deprivation, built-up share, road density, node degree, betweenness, baseline time to hospital.
- **Models:** logistic regression (baseline), random forest, XGBoost.
- **Validation:** spatial block CV (8 × 8-cell blocks, 5 folds, GroupKFold); random stratified CV reported only to quantify spatial-leakage optimism. Metrics: ROC-AUC, PR-AUC, F1, precision, recall.
- **Explainability:** SHAP (TreeExplainer / LinearExplainer) — global mean |SHAP| and beeswarm. Caveat: correlated features share attribution.

## 5. Spatial statistics and inequality (RQ3) — `evaluation/`

- Global Moran's I and LISA (Queen contiguity, row-standardised, 999 permutations).
- Population-weighted Gini of access loss and of hospital travel time (baseline vs flood).
- Concentration index of access loss ranked by deprivation (positive = burden on more deprived).
- Population-weighted access loss by deprivation quintile.

## 6. Prioritisation (RQ5) — `evaluation/prioritisation.py`

- **Priority index** = weighted min–max composite (flood exposure 0.30, access loss 0.35, population 0.20, deprivation 0.15), averaged with the ML probability. Weights are tested in sensitivity analysis.
- **What-if road protection:** for candidate cells with flooded high-betweenness roads, re-open those roads and measure the drop in population-weighted hospital travel time. Ranked list = screening, not engineering design.

## 7. Sensitivity and uncertainty — `evaluation/sensitivity.py`

| Assumption | Values tested |
|---|---|
| SAR water threshold | −20 … −16 dB |
| Design-flood threshold (share of events) | 0.125, 0.25, 0.5 |
| Flooded-road speed factor | 0 (closed), 0.25, 0.5 |
| Grid size | 250 m, 500 m (re-run with config) |
| Priority weights | equal vs default vs expert-elicited |

Event-to-event variability is reported as `access_loss_std`.

## 8. Reproducibility

- All parameters in `config/config.yaml`; fixed random seed.
- `python -m urbanshield.pipeline --mode demo` reproduces every table and figure on synthetic data; `--mode real` on prepared inputs.
- CI runs unit + integration tests on each push.
