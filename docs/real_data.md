# Fast path: everything from Earth Engine (recommended first run)

```bash
pip install earthengine-api geemap rasterio pyproj
python scripts/gee_export_grid_data.py --project YOUR_PROJECT --dry-run   # check plan, no EE call
python scripts/gee_export_grid_data.py --project YOUR_PROJECT             # starts one Drive export
```
1. Watch https://code.earthengine.google.com/tasks until the task `urbanshield_grid_stack` is COMPLETED.
2. Download `urbanshield_grid_stack.tif` from Google Drive → `UrbanShieldAI/` into `data/raw/`.
3. `python scripts/prepare_real_from_gee.py` → writes `data/processed/` and `outputs/real_check/all_layers.png`.
4. **Open `all_layers.png` and the printed layer check before trusting anything**: look for empty (NaN) layers, impossible values (negative population, elevation far outside Dhaka's 0–30 m), and whether the flood layer follows rivers/low land.

Known gaps: ward-level deprivation is not on Earth Engine (stays NaN); OSM roads/facilities come from a separate download.

---

# Running UrbanShield AI on Real Dhaka Data

The demo uses a synthetic city. This guide replaces it with real inputs.

## 1. Install extra packages
```bash
pip install -r requirements-real.txt
earthengine authenticate
```
You need a Google Earth Engine account with a registered cloud project (free for research and non-commercial use).

## 2. Choose flood events
Pick events with documented dates (news archives, FFWC bulletins, ReliefWeb). Record each one and its source in `research/data_inventory.md`, then write `research/flood_events.csv`:
```csv
name,start,end
event_01,YYYY-MM-DD,YYYY-MM-DD
```

## 3. Export Sentinel-1 scenes
`scripts/run_gee_flood.py` exports flood masks computed in GEE. The local pipeline expects **VV backscatter in dB** per event and dry-season scene, so also export (in the GEE Code Editor or with `gee_flood.export_to_drive`):
- `event_XX.tif` — S1 VV (dB) composite for each event window → `data/raw/sar/event_XX.tif`
- `dry_XX.tif` — dry-season VV (dB) scenes → `data/raw/sar/dry_XX.tif`

## 4. Other rasters and vectors → `data/raw/`
| File | Source |
|---|---|
| `boundary.gpkg` | DNCC + DSCC boundary (HDX) |
| `dem.tif` | Copernicus DEM GLO-30 or SRTM |
| `worldpop.tif` | WorldPop population count, Bangladesh, chosen year |
| `chirps_monsoon.tif` | CHIRPS sum Jun–Sep (export from GEE `UCSB-CHG/CHIRPS/DAILY`) |
| `deprivation.gpkg` | Ward polygons with column `deprivation` (0–1), built from BBS indicators |

## 5. Build the grid
```bash
python scripts/prepare_real_grid.py
```
Creates `data/processed/grid.gpkg`, `sar_events.npy`, `sar_reference.npy`, `sar_dry_stack.npy`.
Add a built-up share (ESA WorldCover or GHSL) to the `built_up` column before modelling.

## 6. Run
```bash
python -m urbanshield.pipeline --mode real
streamlit run dashboard/app.py   # choose run "real"
```
OSM roads and facilities are downloaded automatically with OSMnx for the bbox in `config/config.yaml`.

## 7. Checks before using any number
- Validate flood masks against an independent source (`agreement_metrics`).
- Compare OSM facility counts with an official list.
- Run sensitivity (thresholds, speeds, grid size, weights).
- Report limitations honestly in the paper.
