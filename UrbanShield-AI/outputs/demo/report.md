# UrbanShield AI — Run Report (demo)

> **SYNTHETIC DEMO.** These numbers come from a generated test city. They verify that the pipeline works; they are **not** findings about Dhaka and must not be cited as such.

## 1. Flood inventory
- Events processed: **8** (worst event index: 6)
- Flood extent per event (cells): [171, 63, 33, 204, 36, 243, 256, 36]
- Road segments closed in worst event: **580**

## 2. Exposure and accessibility (worst event)
| Indicator | Value |
|---|---|
| Total population | 2,229,529 |
| Population in flooded cells | 446,253 |
| Population that lost hospital access | 729,875 |
| Population that lost access to ≥1 service | 735,120 |
| **Cut off but NOT flooded (indirect impact)** | **289,986** |
| Pop-weighted time to hospital, baseline (min) | 6.25 |
| Pop-weighted time to hospital, flood (min) | 43.78 |

## 3. Model comparison (spatial block CV vs random CV)
| cv | model | roc_auc_mean | roc_auc_std | f1_mean | pr_auc_mean |
|---|---|---|---|---|---|
| random | logistic_regression | 0.968 | 0.007 | 0.919 | 0.952 |
| random | random_forest | 0.996 | 0.001 | 0.963 | 0.995 |
| random | xgboost | 0.997 | 0.001 | 0.965 | 0.996 |
| spatial_block | logistic_regression | 0.957 | 0.038 | 0.852 | 0.933 |
| spatial_block | random_forest | 0.986 | 0.011 | 0.929 | 0.975 |
| spatial_block | xgboost | 0.990 | 0.005 | 0.931 | 0.984 |

Best model under spatial CV: **xgboost**. Positive rate: 45.26%.
Random CV is shown only to expose optimism from spatial autocorrelation.

## 4. SHAP feature importance (xgboost)
| feature | mean_abs_shap |
|---|---|
| deprivation | 1.804 |
| tt_base_hospital | 1.627 |
| flood_frequency | 1.379 |
| dist_river_m | 1.367 |
| pop_density | 1.051 |
| slope_pct | 0.505 |
| betweenness | 0.361 |
| rainfall_mm | 0.298 |
| elevation_m | 0.246 |
| built_up | 0.173 |

## 5. Spatial clustering and inequality
- Global Moran's I (expected access loss): **0.924**
  (p = 0.001)
- LISA clusters: {'LL': 795, 'HH': 421, 'ns': 342, 'excluded': 40, 'LH': 2}
- Pop-weighted Gini of access loss: 0.700
- Gini of hospital travel time: baseline 0.361 → flood 0.597
- Concentration index of loss by deprivation: 0.614
  (positive = burden concentrated in more deprived cells)

### Access loss by deprivation quintile (Q5 = most deprived)
| group | population | mean_access_loss |
|---|---|---|
| Q1 | 311,434 | 2.187 |
| Q2 | 430,293 | 1.844 |
| Q3 | 543,009 | 5.245 |
| Q4 | 562,059 | 28.203 |
| Q5 | 382,734 | 65.293 |

## 6. Top 10 road-protection interventions (hospital access)
| cell_id | n_edges_protected | pw_time_flood_min | pw_time_after_min | benefit_min | benefit_per_edge | rank |
|---|---|---|---|---|---|---|
| 585 | 4 | 43.618 | 42.843 | 0.774 | 0.194 | 1 |
| 815 | 4 | 43.618 | 42.871 | 0.746 | 0.187 | 2 |
| 625 | 4 | 43.618 | 43.012 | 0.606 | 0.151 | 3 |
| 545 | 4 | 43.618 | 43.020 | 0.598 | 0.150 | 4 |
| 897 | 4 | 43.618 | 43.095 | 0.522 | 0.131 | 5 |
| 745 | 4 | 43.618 | 43.129 | 0.489 | 0.122 | 6 |
| 896 | 3 | 43.618 | 43.137 | 0.481 | 0.160 | 7 |
| 505 | 4 | 43.618 | 43.221 | 0.397 | 0.099 | 8 |
| 178 | 4 | 43.618 | 43.459 | 0.159 | 0.040 | 9 |
| 1252 | 3 | 43.618 | 43.518 | 0.100 | 0.033 | 10 |

## 7. Sensitivity (network assumptions)
`edge_flood_share` = minimum share of historical events in which a road's cell flooded for the road to be treated as flooded (design-flood definition); `flooded_speed_factor` = 0 closes flooded roads, >0 slows them.

| edge_flood_share | flooded_speed_factor | n_edges_affected | pw_access_loss_min | pop_lost_access |
|---|---|---|---|---|
| 0.125 | 0.000 | 808 | 44.328 | 928,156 |
| 0.125 | 0.250 | 808 | 5.104 | 0.000 |
| 0.125 | 0.500 | 808 | 1.941 | 0.000 |
| 0.250 | 0.000 | 577 | 36.249 | 789,917 |
| 0.250 | 0.250 | 577 | 3.521 | 0.000 |
| 0.250 | 0.500 | 577 | 1.410 | 0.000 |
| 0.500 | 0.000 | 213 | 22.260 | 549,184 |
| 0.500 | 0.250 | 213 | 1.419 | 0.000 |
| 0.500 | 0.500 | 213 | 0.568 | 0.000 |

_Runtime: 8.8 s_
