# Architecture

```mermaid
flowchart TD
    A[Sentinel-1 SAR · DEM · CHIRPS · WorldPop · OSM · Boundaries] --> B[preprocessing/<br/>grid, alignment, synthetic demo]
    B --> C[geospatial/flood.py<br/>change detection, permanent water, frequency]
    B --> D[accessibility/network.py<br/>Dijkstra baseline]
    C --> E[flood_scenario_graph<br/>close / slow flooded roads]
    D --> E
    E --> F[accessibility_table<br/>access loss, lost access]
    F --> G[modelling/<br/>LR · RF · XGBoost · spatial CV · SHAP]
    F --> H[evaluation/<br/>Moran's I · LISA · Gini · CI]
    G --> I[evaluation/prioritisation.py<br/>priority index · road-protection what-ifs]
    H --> I
    I --> J[outputs/ · report.md · figures]
    J --> K[dashboard/app.py<br/>Streamlit + Plotly]
```

## Module map

| Module | Responsibility |
|---|---|
| `config.py` | Load `config/config.yaml`, output folders |
| `preprocessing/grid.py` | Analysis grid, spatial blocks |
| `preprocessing/synthetic.py` | Synthetic demo city (testing only) |
| `geospatial/flood.py` | Array-based SAR flood detection and validation metrics |
| `geospatial/gee_flood.py` | Earth Engine version + Drive exports |
| `accessibility/network.py` | Travel times, flood scenarios, network features |
| `accessibility/osm_loader.py` | Real OSM roads/facilities → graph convention |
| `modelling/features.py` | Feature list, target definition |
| `modelling/train.py` | Models, spatial CV, SHAP |
| `evaluation/spatial_stats.py` | Moran's I, LISA |
| `evaluation/inequality.py` | Gini, concentration index, quintiles |
| `evaluation/prioritisation.py` | Priority score, intervention ranking |
| `evaluation/sensitivity.py` | Threshold / speed sensitivity |
| `visualisation.py` | Paper-ready static figures |
| `pipeline.py` | End-to-end orchestration + CLI |

## Graph convention
Undirected `networkx.Graph`; nodes have `x`, `y`; edges have `travel_time` (min), `length` (m), `cells` (tuple of grid cell ids). Each grid cell maps to one node via `cell_to_node`.
