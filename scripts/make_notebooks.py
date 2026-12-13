"""Generate the five analysis notebooks (run once; then edit them freely)."""
from pathlib import Path

import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
NB = ROOT / "notebooks"
SETUP = """import sys, warnings
from pathlib import Path
sys.path.insert(0, str(Path.cwd().parent / "src"))
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from urbanshield.config import load_config
from urbanshield.preprocessing.synthetic import generate_demo_city
cfg = load_config()
city = generate_demo_city(cfg)   # SYNTHETIC demo city — replace with real inputs later
grid = city.grid
print(len(grid), "cells |", city.graph.number_of_nodes(), "road nodes |", len(city.facilities), "facilities")"""

BANNER = ("> ⚠️ **Synthetic demo data.** This notebook runs on a generated test city so every step can be "
          "checked end-to-end. Swap in real Dhaka inputs (see `docs/real_data.md`) before drawing conclusions.")

notebooks = {
"01_data_exploration.ipynb": [
 ("md", "# 01 · Data exploration\nExplore the per-cell indicators that feed the framework: terrain, rainfall, population, deprivation, built-up share and facilities.\n\n" + BANNER),
 ("code", SETUP),
 ("code", "grid.drop(columns='geometry').describe().T.round(2)"),
 ("code", """fig, axes = plt.subplots(2, 3, figsize=(15, 9))
for ax, (col, cmap) in zip(axes.ravel(), [("elevation_m","terrain"),("rainfall_mm","Blues"),("pop_density","Purples"),
                                          ("deprivation","YlOrBr"),("built_up","Greys"),("dist_river_m","viridis")]):
    grid.plot(column=col, cmap=cmap, legend=True, ax=ax, legend_kwds={"shrink":0.7}); ax.set_title(col); ax.set_axis_off()
plt.tight_layout()"""),
 ("code", """f = city.facilities
ax = grid.plot(column="pop_density", cmap="Purples", figsize=(7,7))
for t, c in [("hospital","red"),("school","blue"),("emergency","orange")]:
    s = f[f.type==t]; ax.scatter(s.geometry.x, s.geometry.y, c=c, label=f"{t} ({len(s)})", edgecolor="k")
ax.legend(); ax.set_axis_off(); ax.set_title("Facilities over population density")"""),
 ("code", "grid[['elevation_m','rainfall_mm','pop_density','deprivation','built_up','dist_river_m']].corr().round(2)"),
 ("md", "**Data-quality checklist for real data:** CRS harmonised · no-data handled · OSM completeness checked against an independent facility list · population totals compared with BBS census."),
],
"02_flood_mapping.ipynb": [
 ("md", "# 02 · Flood mapping (Sentinel-1 SAR change detection)\nWater = VV < −18 dB; flood = water **and** ≥3 dB darker than the dry-season reference; permanent water removed.\n\n" + BANNER),
 ("code", SETUP),
 ("code", """from urbanshield.geospatial.flood import flood_inventory
inv = flood_inventory(city.sar_events, city.sar_reference, city.sar_dry_stack, cfg["flood"])
print("extent per event (cells):", inv["extent_cells"].tolist(), "| worst:", inv["worst_event"])"""),
 ("code", """fig, axes = plt.subplots(1, 4, figsize=(18, 4.5))
axes[0].imshow(city.sar_reference, cmap="gray"); axes[0].set_title("Dry reference VV (dB)")
axes[1].imshow(city.sar_events[inv["worst_event"]], cmap="gray"); axes[1].set_title("Worst event VV (dB)")
axes[2].imshow(inv["masks"][inv["worst_event"]], cmap="Blues"); axes[2].set_title("Flood mask")
im = axes[3].imshow(inv["frequency"], cmap="Blues"); axes[3].set_title("Flood frequency"); plt.colorbar(im, ax=axes[3])
for a in axes: a.set_axis_off()"""),
 ("code", """# Histogram: why −18 dB? Look for the water/land valley in your real scenes too
plt.hist(city.sar_events[inv["worst_event"]].ravel(), bins=60, color="steelblue")
plt.axvline(cfg["flood"]["vv_water_threshold_db"], color="r", ls="--", label="threshold"); plt.legend(); plt.xlabel("VV (dB)")"""),
 ("code", """from urbanshield.evaluation.sensitivity import threshold_flood_sensitivity
threshold_flood_sensitivity(city.sar_events, city.sar_reference, inv["permanent_water"])"""),
 ("code", """# Validation against an independent reference map (here: a synthetic 'truth' from terrain, for demonstration).
# With real data use an optical (Sentinel-2 NDWI) or manually digitised map — never the same SAR scene.
from urbanshield.geospatial.flood import agreement_metrics
truth = (grid["elevation_m"].values.reshape(inv["frequency"].shape) < 4.2) & ~inv["permanent_water"]
agreement_metrics(inv["masks"][inv["worst_event"]], truth)"""),
 ("md", "**Known limitation:** dense built-up areas cause SAR double-bounce, so urban floods are under-detected. Report this, and test with optical data / flood reports."),
],
"03_accessibility.ipynb": [
 ("md", "# 03 · Road-network accessibility: normal vs flood\nMulti-source Dijkstra from each facility type; flooded road segments are closed (or slowed).\n\n" + BANNER),
 ("code", SETUP),
 ("code", """from urbanshield.geospatial.flood import flood_inventory
from urbanshield.accessibility.network import flood_scenario_graph, accessibility_table
inv = flood_inventory(city.sar_events, city.sar_reference, city.sar_dry_stack, cfg["flood"])
G = city.graph; c2n = {c: c for c in grid.cell_id if c in G}
H, closed = flood_scenario_graph(G, inv["masks"][inv["worst_event"]].ravel().astype(float), 0.3, 0.0)
acc = accessibility_table(G, H, city.facilities, c2n, len(grid), 120)
print(f"closed road segments: {len(closed)} of {G.number_of_edges()}")
acc.describe().T.round(2)"""),
 ("code", """g = grid.merge(acc, on="cell_id")
g.loc[g.is_river, ["tt_base_hospital","tt_flood_hospital","loss_hospital"]] = np.nan
fig, axes = plt.subplots(1, 3, figsize=(17, 5))
for ax, col, t in zip(axes, ["tt_base_hospital","tt_flood_hospital","loss_hospital"], ["Normal","Flood","Loss"]):
    g.plot(column=col, cmap="magma_r", legend=True, ax=ax, missing_kwds={"color":"lightgrey"}); ax.set_title(f"Hospital access — {t} (min)"); ax.set_axis_off()"""),
 ("code", """pop = g.population.values
indirect = (~inv["masks"][inv["worst_event"]].ravel()) & g.any_lost.values
print(f"Population cut off from ≥1 service: {pop[g.any_lost.values].sum():,.0f}")
print(f"...of which NOT in a flooded cell (indirect impact): {pop[indirect].sum():,.0f}")"""),
 ("md", "The *indirect impact* line is the core argument of the project: flood maps alone miss people who stay dry but cannot reach services."),
],
"04_ml_modelling.ipynb": [
 ("md", "# 04 · Machine learning + SHAP\nPredict *high accessibility vulnerability* from pre-flood indicators; compare models under **spatial-block** and random CV; explain with SHAP.\n\n" + BANNER),
 ("code", """import sys, warnings
from pathlib import Path
sys.path.insert(0, str(Path.cwd().parent / "src")); warnings.filterwarnings("ignore")
import matplotlib.pyplot as plt
from urbanshield.pipeline import run
res = run("demo", make_figures=False, quick=True)   # full pipeline, quick settings
grid = res["grid"]"""),
 ("code", "res['cv_summary'].round(3)"),
 ("code", """cv = res["cv_summary"]
cv.pivot(index="model", columns="cv", values="roc_auc_mean").plot.bar(rot=0, ylim=(0.4,1), title="ROC-AUC: random vs spatial CV")"""),
 ("code", """s = res["shap"].iloc[::-1]
plt.barh(s.feature, s.mean_abs_shap); plt.title("Mean |SHAP|"); plt.tight_layout()"""),
 ("code", """ax = grid.plot(column="vuln_prob", cmap="OrRd", legend=True, figsize=(7,7), missing_kwds={"color":"lightgrey"})
ax.set_title("Predicted vulnerability probability"); ax.set_axis_off()"""),
 ("md", "**Reading the results honestly:** the gap between random and spatial CV is spatial-leakage optimism. Report spatial CV in the paper. On real data, also check calibration and residual spatial autocorrelation."),
],
"05_spatial_analysis.ipynb": [
 ("md", "# 05 · Spatial statistics, inequality and prioritisation\nMoran's I / LISA, Gini and concentration index, priority score and road-protection what-ifs.\n\n" + BANNER),
 ("code", """import sys, warnings, json
from pathlib import Path
sys.path.insert(0, str(Path.cwd().parent / "src")); warnings.filterwarnings("ignore")
import matplotlib.pyplot as plt, pandas as pd
from urbanshield.pipeline import run
res = run("demo", make_figures=False, quick=True); grid = res["grid"]; m = res["metrics"]
print(json.dumps({"moran": m["morans_i_access_loss"], "inequality": m["inequality"]}, indent=2))"""),
 ("code", """colors = {"HH":"#d7191c","LL":"#2c7bb6","HL":"#fdae61","LH":"#abd9e9","ns":"#eeeeee","excluded":"#bdbdbd"}
ax = grid.plot(color=grid.lisa.map(colors), figsize=(7,7)); ax.set_title("LISA clusters of access loss"); ax.set_axis_off()"""),
 ("code", """q = pd.read_csv(res["out"] / "deprivation_quintiles.csv")
q.plot.bar(x="group", y="mean_access_loss", rot=0, legend=False, title="Access loss by deprivation quintile (Q5 most deprived)")"""),
 ("code", """ax = grid.plot(column="priority", cmap="RdYlGn_r", legend=True, figsize=(7,7), missing_kwds={"color":"lightgrey"})
ax.set_title("Adaptation priority"); ax.set_axis_off()"""),
 ("code", "res['interventions'].head(10).round(3)"),
 ("md", "Priority weights live in `config/config.yaml`. Test alternative weightings (sensitivity) and discuss them with planners before treating any ranking as a recommendation."),
],
}

for name, cells in notebooks.items():
    nb = nbf.v4.new_notebook()
    nb.cells = [nbf.v4.new_markdown_cell(c) if k == "md" else nbf.v4.new_code_cell(c) for k, c in cells]
    nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
    nbf.write(nb, NB / name)
    print("wrote", name)
