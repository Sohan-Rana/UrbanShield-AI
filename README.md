# UrbanShield AI

**An Explainable Geospatial AI Framework for Assessing Flood-Induced Disruptions in Essential Urban Service Accessibility in Dhaka, Bangladesh**

![Status](https://img.shields.io/badge/status-v0.1%20pipeline%20ready-orange)
![Tests](https://github.com/Sohan-Rana/UrbanShield-AI/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Domain](https://img.shields.io/badge/domain-Climate%20Tech%20%7C%20Geospatial%20AI-green)
![License](https://img.shields.io/badge/license-MIT-lightgrey)

> Most flood studies answer *"where will it flood?"*
> UrbanShield AI asks the next question: **"When it floods, who loses access to hospitals, schools and emergency services — and where should we act first?"**

## ⚡ Quickstart (5 minutes, no data download)

```bash
git clone https://github.com/Sohan-Rana/UrbanShield-AI.git
cd UrbanShield-AI
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt && pip install -e .

python -m urbanshield.pipeline --mode demo   # full pipeline on a synthetic test city (~10 s)
streamlit run dashboard/app.py               # interactive dashboard
pytest -q                                    # 17 tests
```

The pipeline writes maps, tables, metrics and a Markdown report to `outputs/demo/`.

![Dashboard](docs/images/dashboard.png)

![Overview maps](docs/images/overview_maps.png)

> ⚠️ **Demo results are synthetic.** The demo city is generated to test and show the method end-to-end. Its numbers are **not** findings about Dhaka. Real-data mode is described in [`docs/real_data.md`](docs/real_data.md).

### Preliminary real-data scenario (Dhaka, 13 July 2026)

Roads near news-reported waterlogging spots are **assumed** closed, and travel times on the OpenStreetMap network are compared with normal conditions.

| Input | Status |
|---|---|
| Population grid (Earth Engine export) | ✅ used |
| OSM roads and facilities | ✅ used (completeness not yet checked) |
| Waterlogging spots | 🟡 news reports, one event, locations under review |
| Traffic congestion | ⬜ not modelled |
| Deprivation data | ⬜ missing |

This is a scenario, not a measurement of real closures, and not a final finding.

```bash
python scripts/prepare_real_from_gee.py
python scripts/download_osm.py
python scripts/run_hotspot_access.py
streamlit run dashboard/app.py
```

### What is already implemented (v0.1)

| Component | Status | Code |
|---|---|---|
| Sentinel-1 change-detection flood mapping + validation metrics | ✅ | `geospatial/flood.py` |
| Earth Engine export workflow | ✅ (needs GEE account) | `geospatial/gee_flood.py`, `scripts/run_gee_flood.py` |
| Road-network accessibility, normal vs flood (multi-source Dijkstra) | ✅ | `accessibility/network.py` |
| OSM roads & facilities loader | ✅ (needs internet + osmnx) | `accessibility/osm_loader.py` |
| Logistic Regression / Random Forest / XGBoost + spatial block CV | ✅ | `modelling/train.py` |
| SHAP explanations | ✅ | `modelling/train.py` |
| Moran's I, LISA, Gini, concentration index | ✅ | `evaluation/` |
| Priority index + road-protection what-if ranking | ✅ | `evaluation/prioritisation.py` |
| Sensitivity analysis | ✅ | `evaluation/sensitivity.py` |
| Streamlit dashboard | ✅ | `dashboard/app.py` |
| 5 executed notebooks, tests, CI | ✅ | `notebooks/`, `tests/`, `.github/` |
| Real Dhaka data run | 🟡 preliminary scenario (one event) | `scripts/run_hotspot_access.py` |

---

## Table of Contents

- [Overview](#overview)
- [Problem Statement](#problem-statement)
- [Research Questions](#research-questions)
- [Objectives](#objectives)
- [Expected Contributions](#expected-contributions)
- [Study Area](#study-area)
- [Data Sources](#data-sources)
- [Methodology](#methodology)
- [System Architecture](#system-architecture)
- [Tech Stack](#tech-stack)
- [Repository Structure](#repository-structure)
- [Getting Started](#getting-started)
- [Development Roadmap (18 Weeks)](#development-roadmap-18-weeks)
- [Future Plan](#future-plan)
- [Research Publication Plan](#research-publication-plan)
- [Limitations and Ethics](#limitations-and-ethics)
- [Related Projects](#related-projects)
- [Citation](#citation)
- [Author](#author)
- [License](#license)

---

## Overview

UrbanShield AI is a research-first climate-tech project that studies how urban flooding disrupts access to essential public services in Dhaka, one of the most densely populated and flood-exposed cities in the world.

The project combines **satellite remote sensing (Sentinel-1 SAR)**, **road-network analysis**, **population data**, **explainable machine learning** and **spatial statistics** to:

1. Map historical flood exposure across Dhaka.
2. Measure how accessibility to hospitals, schools and emergency facilities changes when flooded roads become unusable.
3. Identify communities that face disproportionate access loss.
4. Produce a transparent, evidence-based adaptation priority map for planners.

The final outputs are a peer-reviewed research paper, a reproducible open-source pipeline and an interactive Streamlit dashboard.

---

## Problem Statement

Knowing *where* flooding happens is not enough. During a flood, a family may live outside the flooded zone but still be unable to reach a hospital because every route passes through inundated roads. These **indirect impacts** on service access are rarely quantified in Bangladeshi cities, and they fall hardest on low-income and high-density neighbourhoods.

Planners need answers to:

- Which neighbourhoods face the highest flood exposure?
- How much does flooding increase travel time to essential services?
- Which communities lose access first, and why?
- Where would investment in roads, drainage or new facilities improve resilience the most?

---

## Research Questions

| ID | Research Question |
|----|-------------------|
| **RQ1** | How can satellite-derived observations and geospatial indicators be integrated to identify urban flood exposure in Dhaka? |
| **RQ2** | How does flood-induced road disruption change access to essential urban services? |
| **RQ3** | Which communities experience disproportionate accessibility disadvantages during flood events? |
| **RQ4** | Which environmental, infrastructural and demographic indicators contribute most to accessibility vulnerability? |
| **RQ5** | How can explainable machine learning support transparent climate-adaptation prioritisation? |

---

## Objectives

1. Build a historical flood inventory for Dhaka from multiple Sentinel-1 SAR flood events.
2. Integrate flood extent with elevation, rainfall, land-use and population data.
3. Map the distribution of hospitals, schools and emergency facilities.
4. Quantify accessibility loss under normal vs. flood scenarios using road-network routing.
5. Measure spatial inequality in service access across socioeconomic groups.
6. Train interpretable ML models (with SHAP) to identify drivers of vulnerability.
7. Develop an adaptation prioritisation framework.
8. Validate the methodology and document its limitations for full reproducibility.

---

## Expected Contributions

> These are *hypothesised* contributions. They will be confirmed only after the literature review and experimental validation.

- **Flood-induced service accessibility analysis** — moving from flood susceptibility to the *consequences* of flooding on service access.
- **Multi-dimensional vulnerability assessment** — combining hazard exposure, terrain, network connectivity and population vulnerability.
- **Explainable geospatial AI** — interpretable models instead of black-box risk scores.
- **Spatial equity analysis** — quantifying who is left behind during floods.
- **Transparent adaptation prioritisation** — a reproducible method planners can audit and reuse.

---

## Study Area

- **Primary:** Dhaka Metropolitan Region, Bangladesh (DNCC + DSCC)
- **Spatial unit:** Ward level and/or a regular analysis grid (e.g. 250 m – 500 m)
- **Temporal scope:** Historical flood events from the Sentinel-1 era (2015 onward)

---

## Data Sources

| Category | Dataset | Purpose |
|----------|---------|---------|
| Remote sensing | [Sentinel-1 SAR GRD](https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_S1_GRD) | Flood extent mapping |
| Remote sensing | Sentinel-2 (optional) | Land cover, water validation |
| Terrain | Copernicus DEM / SRTM | Elevation, slope, low-lying areas |
| Climate | [CHIRPS](https://www.chc.ucsb.edu/data/chirps) | Historical rainfall |
| Population | [WorldPop](https://www.worldpop.org/) | Population exposure |
| Socioeconomic | Bangladesh Bureau of Statistics (BBS) | Vulnerability indicators (where available) |
| Infrastructure | [OpenStreetMap](https://www.openstreetmap.org/) | Roads, hospitals, schools, emergency facilities |
| Boundaries | [Humanitarian Data Exchange](https://data.humdata.org/) | Administrative boundaries |
| Validation | Historical flood reports and records | Independent validation |

For every dataset the repository documents: provider, spatial resolution, temporal coverage, CRS, licence, data quality, missing values and known limitations (see `research/data_inventory.md`).

> No dataset, observation or geographic information in this project is fabricated. OSM completeness for Dhaka will be assessed, not assumed.

---

## Methodology

```
Phase A — Literature Review & Research Gap
Phase B — Data Collection & Preprocessing
Phase C — Historical Flood Mapping (Sentinel-1 SAR)
Phase D — Road-Network Accessibility Modelling
Phase E — Machine Learning & Explainability
Phase F — Spatial Statistics & Inequality Analysis
Phase G — Scenario Simulation & Adaptation Prioritisation
Phase H — Validation, Sensitivity & Uncertainty Analysis
```

### 1. Flood Mapping
- Change detection / thresholding on Sentinel-1 VV/VH backscatter in Google Earth Engine.
- Separate permanent water bodies from temporary inundation.
- Build a multi-event flood frequency map.

### 2. Accessibility Modelling
- Build Dhaka's road network with **OSMnx**.
- **Baseline scenario:** shortest-path travel time from each grid cell / ward to the nearest hospital, school and emergency facility.
- **Flood scenarios:** remove or penalise flooded road segments and recompute routes.
- **Accessibility loss** = flood-scenario travel time − baseline travel time (plus loss of reachability).

### 3. Machine Learning
- Models: Logistic Regression (baseline), Random Forest, XGBoost.
- Target: high vs. low accessibility vulnerability (or a continuous loss score).
- **SHAP** to explain which features drive vulnerability.

### 4. Spatial Statistics
- Global and Local Moran's I (PySAL) to detect clusters of access loss.
- Inequality metrics (e.g. Gini / concentration index) across population groups.

### 5. Validation
- **Spatial cross-validation** to avoid leakage from spatial autocorrelation.
- ROC-AUC, F1-score, precision/recall where classification applies.
- Flood maps validated separately from accessibility results.
- Sensitivity analysis (grid size, flood thresholds, speed assumptions) and uncertainty analysis.

---

## System Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                  Multi-source Data Collection                │
│   Sentinel-1 • DEM • CHIRPS • WorldPop • OSM • Boundaries    │
└──────────────────────────────┬───────────────────────────────┘
                               ▼
┌──────────────────────────────────────────────────────────────┐
│                    Geospatial Processing                     │
│   Cleaning • CRS harmonisation • Raster alignment • Grid     │
└───────┬──────────────────────┬──────────────────────┬────────┘
        ▼                      ▼                      ▼
┌───────────────┐   ┌──────────────────────┐   ┌───────────────┐
│ Flood Exposure│   │ Service Accessibility│   │    Social     │
│   (SAR + DEM) │   │  (OSMnx + NetworkX)  │   │ Vulnerability │
└───────┬───────┘   └──────────┬───────────┘   └───────┬───────┘
        └──────────────────────┼───────────────────────┘
                               ▼
┌──────────────────────────────────────────────────────────────┐
│          Explainable AI + Spatial Statistics                 │
│     Random Forest • XGBoost • SHAP • Moran's I • Gini        │
└──────────────────────────────┬───────────────────────────────┘
                               ▼
┌──────────────────────────────────────────────────────────────┐
│                   UrbanShield AI Dashboard                   │
│  Risk maps • Scenario comparison • Priority zones • Reports  │
└──────────────────────────────────────────────────────────────┘
```

---

## Tech Stack

| Area | Tools |
|------|-------|
| Language | Python 3.10+ |
| Satellite processing | Google Earth Engine (Python API / geemap) |
| GIS | GeoPandas, Rasterio, Shapely, QGIS |
| Network analysis | OSMnx, NetworkX |
| Machine learning | scikit-learn, XGBoost |
| Explainability | SHAP |
| Spatial statistics | PySAL (esda, libpysal) |
| Visualisation | Matplotlib, Plotly, Folium |
| Dashboard | Streamlit |
| Database | PostgreSQL + PostGIS |
| Workflow | Jupyter, VS Code, Git, GitHub |

---

## Repository Structure

```
UrbanShield-AI/
├── config/config.yaml            # all parameters (thresholds, speeds, weights, CV)
├── src/urbanshield/
│   ├── preprocessing/            # grid, synthetic demo city
│   ├── geospatial/               # SAR flood mapping (numpy + Earth Engine)
│   ├── accessibility/            # road network, flood scenarios, OSM loader
│   ├── modelling/                # features, models, spatial CV, SHAP
│   ├── evaluation/               # spatial stats, inequality, prioritisation, sensitivity
│   ├── visualisation.py          # paper-ready figures
│   └── pipeline.py               # end-to-end CLI
├── dashboard/app.py              # Streamlit dashboard
├── notebooks/01–05_*.ipynb       # exploration → flood → accessibility → ML → spatial
├── scripts/                      # GEE export, real-data grid prep, notebook tools
├── tests/                        # unit + integration tests
├── research/                     # literature review, data inventory, methodology, paper draft, future plan
├── docs/                         # architecture, real-data guide, images
├── data/{raw,processed,validation}/
└── outputs/demo/                 # demo results (report.md, figures, GeoJSON, CSV)
```

## Getting Started

```bash
make install     # dev dependencies + editable install
make demo        # full demo run with figures
make dashboard   # Streamlit app
make test        # pytest
make notebooks   # re-execute notebooks
```

Real data (Sentinel-1 via Google Earth Engine + OpenStreetMap):

```bash
pip install -r requirements-real.txt
earthengine authenticate
python scripts/run_gee_flood.py --project YOUR_GEE_PROJECT --events research/flood_events.csv --ref-years 2019 2020 2021
python scripts/prepare_real_grid.py
python -m urbanshield.pipeline --mode real
```
Full guide: [`docs/real_data.md`](docs/real_data.md).

---

## Development Roadmap (18 Weeks)

| Weeks | Phase | Key Tasks | Deliverable |
|-------|-------|-----------|-------------|
| 1–2 | Literature review | Read 25–35 papers, comparison matrix, finalise RQs, dataset feasibility | Research proposal + literature review |
| 3–5 | Data engineering | Study boundary, Sentinel-1, DEM, CHIRPS, WorldPop, OSM roads & facilities | Clean geospatial dataset |
| 6–8 | Geospatial analysis | Flood extent extraction, road network, baseline accessibility, population exposure | Initial maps + baseline results |
| 9–11 | AI/ML modelling | Feature engineering, model training, spatial CV, SHAP | Validated models + comparison |
| 12–13 | Resilience analysis | Flood scenarios, accessibility loss, inequality, prioritisation | Core research findings |
| 14–15 | Dashboard | Interactive maps, scenario comparison, exports | Working prototype |
| 16–17 | Paper writing | Abstract → Conclusion | Full paper draft |
| 18 | Finalisation | Reproducibility check, documentation, formatting, venue selection | Submission-ready package |

### Progress Checklist

- [ ] Literature review and research gap
- [ ] Data inventory and feasibility report
- [ ] Sentinel-1 flood inventory
- [x] Road network and facility dataset
- [ ] Baseline accessibility analysis
- [ ] Flood-scenario accessibility analysis
- [ ] ML models + SHAP explanations
- [ ] Spatial statistics and inequality analysis
- [x] Pipeline code, tests, CI (synthetic demo)
- [x] Streamlit dashboard (demo)
- [ ] Paper draft
- [ ] Conference submission

---

## Future Plan

UrbanShield AI is designed to grow beyond the first paper. After v1.0, the plan is:

### Phase 2 — Journal Extension (Months 5–8)
- Extend the conference paper into a **Scopus/Q1–Q2 journal article**.
- Add more flood events and a longer temporal series.
- Compare additional models (e.g. LightGBM, graph-based models) and stronger uncertainty quantification.
- Add ground validation using field surveys or local government flood reports.

### Phase 3 — Multi-Hazard Integration (Months 6–10)
- Add **urban heat** exposure (building on UrbanHeat-Equity-BD) and **waterlogging** to create a true multi-hazard index.
- Study compound events: heavy rainfall + heat + service disruption.

### Phase 4 — Multi-City Scale-Up (Months 8–12)
- Apply the framework to **Chattogram, Sylhet, Khulna and Gazipur**.
- Test model transferability between cities (train on Dhaka, test elsewhere).
- Release a national comparison of service-access resilience.

### Phase 5 — Near-Real-Time Monitoring (Year 2)
- Automate Sentinel-1 ingestion to update flood maps after new acquisitions.
- Integrate rainfall forecasts to produce **anticipatory accessibility alerts**.
- Bangla-language alerts and reports, linking with FloodSense BD early-warning work.

### Phase 6 — Decision-Support Platform (Year 2)
- Move from Streamlit prototype to a production web app (FastAPI + React + PostGIS).
- Role-based views for city corporations, NGOs, hospitals and researchers.
- Open API for researchers and humanitarian organisations.
- What-if planning tool: *"If a new hospital or drainage upgrade is built here, how much access is restored?"*

### Phase 7 — Partnerships and Impact
- Seek an academic mentor / co-authors at DIU or partner universities.
- Explore collaboration with city corporations (DNCC/DSCC), BWDB, humanitarian organisations and climate-resilience programmes.
- Open-data release of processed, licence-compliant layers for other researchers.
- Apply to climate-tech grants, research funds and student innovation competitions.

### Long-Term Vision
Build UrbanShield AI into an **open, explainable climate-resilience intelligence platform for South Asian cities** — helping planners protect access to life-saving services before, during and after climate disasters.

---

## Research Publication Plan

**Working title:**
*UrbanShield AI: An Explainable Geospatial Framework for Assessing Flood-Induced Disruptions in Essential Urban Service Accessibility in Dhaka, Bangladesh*

**Strategy:** Conference paper first → extended journal paper later.

**Candidate venues (to be verified against 2027 calls for papers, scope and deadlines):**
- IEEE International Geoscience and Remote Sensing Symposium (IGARSS)
- IEEE International Conference on Big Data
- ACM SIGCAS/SIGCHI Conference on Computing and Sustainable Societies (COMPASS)
- Relevant IEEE regional conferences in South Asia

These are potential targets, not guaranteed acceptance.

---

## Limitations and Ethics

- **OSM completeness:** roads and facilities in parts of Dhaka may be incomplete or outdated.
- **SAR limitations:** urban flood detection is harder in dense built-up areas due to radar double-bounce and shadow effects.
- **Socioeconomic data:** fine-grained deprivation data may be limited or outdated.
- **Travel-time assumptions:** speeds and flood-depth thresholds are modelled assumptions and will be tested through sensitivity analysis.
- **Responsible use:** results support planning and research; they are not official emergency guidance.
- **Privacy:** only aggregated, publicly available data is used. No personal data is collected.

---

## Related Projects

- **FloodSense BD** — AI flood forecasting and Bangla early-warning system.
- **UrbanHeat-Equity-BD** — Urban heat exposure and green-space inequality in Dhaka.
- **EarthLens** — Bangladesh environmental trends (NASA Space Apps 2026).
- **BanglaJobGuard** — AI for detecting fraudulent job ads.

UrbanShield AI is distinct from these: it focuses on the **consequences of flooding for access to essential services**, not on flood forecasting or heat exposure alone.

---

## Citation

If you use this work, please cite (to be updated after publication):

```bibtex
@misc{rana2027urbanshield,
  author       = {Sohan Rana},
  title        = {UrbanShield AI: An Explainable Geospatial Framework for Assessing
                  Flood-Induced Disruptions in Essential Urban Service Accessibility
                  in Dhaka, Bangladesh},
  year         = {2027},
  howpublished = {\url{https://github.com/Sohan-Rana/UrbanShield-AI}}
}
```

---

## Author

**Sohan Rana (SR)**
Software Engineering,  Dhaka, Bangladesh


Contributions, suggestions and collaboration requests are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).

---

## License

This project is released under the **MIT License**. Third-party datasets remain under their own licences (e.g. OpenStreetMap — ODbL; Copernicus Sentinel data — Copernicus licence; WorldPop — CC BY 4.0).
