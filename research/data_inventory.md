# Data Inventory and Feasibility Report

Fill every field before using a dataset in an experiment. Check resolution, coverage and licence on the provider's own page — do not copy values from this template.

**Status key:** ⬜ not checked · 🟨 checked, issues noted · ✅ ready

| Dataset | Provider / link | Purpose | Spatial res. | Temporal coverage | CRS | Licence | Missing / quality notes | Processing | Validation limits | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| Sentinel-1 GRD (VV/VH) | [GEE catalog](https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_S1_GRD) | Flood extent | | | | | | Speckle filter, dB, change detection | Urban double-bounce | ⬜ |
| Sentinel-2 SR (optional) | [Copernicus Data Space](https://dataspace.copernicus.eu/) | Optical validation (NDWI) | | | | | Cloud cover in monsoon | | | ⬜ |
| JRC Global Surface Water | GEE `JRC/GSW1_4/GlobalSurfaceWater` | Permanent water mask | | | | | | | | ⬜ |
| Copernicus DEM / SRTM | Copernicus / GEE | Elevation, slope | | | | | Building-height bias in cities | | | ⬜ |
| CHIRPS | [CHC UCSB](https://www.chc.ucsb.edu/data/chirps) | Rainfall | | | | | Coarse for a single city | | | ⬜ |
| WorldPop | [worldpop.org](https://www.worldpop.org/) | Population | | | | | Model-based estimates | Sum to grid | Compare with BBS census | ⬜ |
| BBS indicators | Bangladesh Bureau of Statistics | Deprivation | | | | | Ward-level availability? | Join to wards | | ⬜ |
| OSM roads | [openstreetmap.org](https://www.openstreetmap.org/) via OSMnx | Network | | | | ODbL | Completeness varies | Simplify, speeds | | ⬜ |
| OSM facilities | OSM via OSMnx | Hospitals, schools, emergency | | | | ODbL | Check vs official lists | Snap to network | | ⬜ |
| Admin boundaries | [HDX](https://data.humdata.org/) | Study area, wards | | | | | | | | ⬜ |
| Historical flood records | News, FFWC bulletins, ReliefWeb | Event dates + validation | | | | | Reporting bias | Digitise | | ⬜ |

## Flood event selection

List the events you will map. Each needs a documented source.

| Event ID | Start | End | Source (URL / document) | S1 scenes available? | Notes |
|---|---|---|---|---|---|
| event_2026_07_13 | 2026-07-13 | 2026-07-14 | [Prothom Alo, 14 Jul 2026](https://en.prothomalo.com/amp/story/bangladesh/city/usi0knq887): heavy rain Sat night to Sun morning plus Monday morning; waterlogging at Mirpur, Motijheel, Arambagh, New Market etc. | Yes: 2026-07-13 12:03 UTC, ASCENDING, relative orbit 114 (checked in GEE). Dry reference Jan-Mar 2026: 6 scenes on orbit 114. | Drainage waterlogging, not river flood: SAR under-detection in dense urban areas expected. No rainfall total in the article. |
| event_02 | | | | | |

Save the final list as `research/flood_events.csv` (columns `name,start,end`) for `scripts/run_gee_flood.py`.

## OSM completeness check

| Facility type | OSM count | Official / independent count | Source | Coverage % |
|---|---|---|---|---|
| Hospitals | | | | |
| Schools | | | | |
| Fire / emergency | | | | |

## Feasibility decision

- [ ] Enough S1 events with documented dates (target ≥ 5) — 1 of 5 so far
- [ ] Independent validation data available for flood maps
- [ ] Facility coverage acceptable (or limitation documented)
- [ ] Deprivation indicator at ward level available
- [ ] Decision: proceed / adjust scope (write reason)
