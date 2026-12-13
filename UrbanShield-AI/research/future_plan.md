# Future Plan and Roadmap

## v1.0 — Conference paper (18 weeks)

| Weeks | Phase | Deliverable | Done |
|---|---|---|---|
| 1–2 | Literature review, research gap, data feasibility | `literature_review.md`, `data_inventory.md` | ⬜ |
| 3–5 | Data engineering (S1, DEM, CHIRPS, WorldPop, OSM, boundaries) | `data/processed/` + `grid.gpkg` | ⬜ |
| 6–8 | Flood inventory + baseline accessibility | Maps, validation table | ⬜ |
| 9–11 | ML + spatial CV + SHAP | Model comparison | ⬜ |
| 12–13 | Scenarios, inequality, prioritisation | Core findings | ⬜ |
| 14–15 | Dashboard on real data, deploy (Streamlit Community Cloud) | Live demo link | ⬜ |
| 16–17 | Paper writing | Full draft | ⬜ |
| 18 | Reproducibility check, formatting, submission | Submission package | ⬜ |

Software already in place (v0.1): full pipeline on synthetic data, tests, CI, dashboard, notebooks. Remaining software work for v1.0 is mainly real-data loading and calibration.

## Phase 2 — Journal extension (months 5–8)
- More flood events, longer time series; flood **depth** (DEM + water level) and depth–speed functions instead of binary closure.
- Extra models (LightGBM, spatial random forest, graph neural networks on the road graph).
- Uncertainty: bootstrap CIs, Monte Carlo over thresholds and speeds.
- Ground validation: field survey or city-corporation waterlogging reports.
- Target: Scopus-indexed Q1–Q2 journal (verify scope and APC).

## Phase 3 — Multi-hazard (months 6–10)
- Add heat exposure (link with UrbanHeat-Equity-BD) and waterlogging → multi-hazard service-access index.
- Compound events: heavy rain + heat + disruption.

## Phase 4 — Multi-city (months 8–12)
- Chattogram, Sylhet, Khulna, Gazipur.
- Transferability: train on Dhaka, test on other cities.

## Phase 5 — Near-real-time monitoring (year 2)
- Automated Sentinel-1 ingestion after each acquisition.
- Rainfall-forecast-driven anticipatory accessibility alerts, Bangla-language output (link with FloodSense BD).

## Phase 6 — Decision-support platform (year 2)
- FastAPI + React + PostGIS; role-based views for city corporations, NGOs, hospitals.
- Open API; what-if tool for new facilities, drainage and road raising.

## Phase 7 — Partnerships and impact
- Academic mentor / co-authors at DIU or partner universities.
- Engage DNCC/DSCC, BWDB, humanitarian organisations.
- Open-data release of licence-compliant layers.
- Grants, climate-tech competitions, student innovation programmes.

## Long-term vision
An open, explainable climate-resilience intelligence platform for South Asian cities that helps protect access to life-saving services before, during and after disasters.
