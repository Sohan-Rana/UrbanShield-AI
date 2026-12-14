"""UrbanShield AI — interactive research dashboard (Streamlit).

Run:
    python -m urbanshield.pipeline --mode demo     # produce outputs first
    streamlit run dashboard/app.py
"""
from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
REAL = OUT / "real"
SCENARIOS = {"A_trusted_roads": "Trusted road spots", "B_all_roads": "All road spots",
             "C_all_spots": "All spots incl. neighbourhoods"}

st.set_page_config(page_title="UrbanShield AI", page_icon="🛡️", layout="wide")

LAYERS = {
    "Flood frequency (share of events)": ("flood_frequency", "Blues"),
    "Baseline time to hospital (min)": ("tt_base_hospital", "Viridis_r"),
    "Flood-scenario time to hospital (min)": ("tt_flood_hospital", "Viridis_r"),
    "Expected access loss (min)": ("access_loss", "Magma_r"),
    "ML vulnerability probability": ("vuln_prob", "OrRd"),
    "Adaptation priority score": ("priority", "RdYlGn_r"),
    "Population": ("population", "Purples"),
    "Deprivation proxy": ("deprivation", "YlOrBr"),
    "Elevation (m)": ("elevation_m", "earth"),
}
LISA_COLORS = {"HH": "#d7191c", "LL": "#2c7bb6", "HL": "#fdae61", "LH": "#abd9e9", "ns": "#eeeeee",
               "excluded": "#bdbdbd"}


@st.cache_data
def load(mode: str):
    d = OUT / mode
    grid = gpd.read_file(d / "grid_results_wgs84.geojson")
    fac = gpd.read_file(d / "facilities_wgs84.geojson")
    roads = gpd.read_file(d / "roads_wgs84.geojson")
    metrics = json.loads((d / "metrics.json").read_text())
    tables = {n: pd.read_csv(d / f"{n}.csv") for n in
              ["cv_summary", "shap_importance", "interventions", "deprivation_quintiles",
               "sensitivity_network", "sensitivity_sar"]}
    return grid, fac, roads, metrics, tables


def show_real():
    """Preliminary real-data view: the hotspot road-closure scenario."""
    res = pd.read_csv(REAL / "hotspot_access.csv")
    st.info("**Preliminary real-data scenario.** Dhaka population grid and OpenStreetMap roads; waterlogging "
            "spots from news reports of one event (13 July 2026). Roads near the spots are ASSUMED closed. "
            "Traffic congestion is not modelled and spot locations are still being checked.", icon="ℹ️")
    st.title("UrbanShield AI")
    st.markdown("*If roads near reported waterlogging were closed, who would find it harder to reach services?*")

    a, b, c3 = st.columns(3)
    scenario = a.selectbox("Spots used", list(res["scenario"].unique()),
                           format_func=lambda x: SCENARIOS.get(x, x))
    radius = b.selectbox("Closure radius (m)", sorted(res["radius_m"].unique(), reverse=True))
    facility = c3.selectbox("Service", ["hospital", "school", "emergency"],
                            format_func=lambda x: "hospital / clinic" if x == "hospital" else x)
    row = res[(res["scenario"] == scenario) & (res["radius_m"] == radius) & (res["facility"] == facility)].iloc[0]

    m = st.columns(4)
    m[0].metric("Spots used", f"{row['spots']:.0f}")
    m[1].metric("People delayed 5+ min", f"{row['pop_delayed_5min']:,.0f}")
    m[2].metric("Nearest junction closed", f"{row['pop_cut_off']:,.0f}",
                help="Every road at the cell's nearest junction is closed. Partly a modelling artefact: "
                     "do not read it as people physically stranded.")
    m[3].metric("Mean extra time", f"{row['mean_delay_min']:.2f} min",
                help="Population-weighted, among people who can still reach the service")

    png = REAL / "hotspot_access_map.png"
    if png.exists():
        st.subheader("Map: trusted road spots, 250 m, hospital / clinic")
        st.caption("This picture is fixed; it does not change with the selections above.")
        st.image(str(png), width=700)
    st.subheader("All scenarios")
    st.dataframe(res, use_container_width=True, hide_index=True)
    st.download_button("Results (CSV)", (REAL / "hotspot_access.csv").read_bytes(), "hotspot_access.csv")


has_real = (REAL / "hotspot_access.csv").exists()
modes = [p.name for p in OUT.iterdir() if (p / "metrics.json").exists() and p.name != "real"] if OUT.exists() else []
if has_real:
    views = ["Real data (preliminary)"] + (["Demo (synthetic)"] if modes else [])
    if st.sidebar.radio("Results", views) == views[0]:
        show_real()
        st.stop()
if not modes:
    st.error("No pipeline outputs found. Run `python -m urbanshield.pipeline --mode demo` first.")
    st.stop()

with st.sidebar:
    st.title("🛡️ UrbanShield AI")
    st.caption("Flood-induced disruption of essential service access")
    mode = st.selectbox("Run", modes, index=modes.index("demo") if "demo" in modes else 0)
    layer_name = st.selectbox("Map layer", list(LAYERS))
    show_fac = st.checkbox("Show facilities", True)
    show_roads = st.checkbox("Show flooded roads (worst event)", False)
    opacity = st.slider("Layer opacity", 0.2, 1.0, 0.7)
    basemap = st.selectbox("Basemap", ["carto-positron", "open-street-map", "white-bg"],
                           help="Use 'white-bg' when offline (no map tiles needed)")

grid, fac, roads, metrics, T = load(mode)
if metrics.get("synthetic"):
    st.warning("**Synthetic demo data.** This run uses a generated test city to demonstrate the method. "
               "Numbers are not findings about Dhaka.", icon="⚠️")

st.title("UrbanShield AI")
st.markdown("*When it floods, who loses access to hospitals, schools and emergency services — "
            "and where should we act first?*")

e, q = metrics["exposure"], metrics["inequality"]
c = st.columns(5)
c[0].metric("Population", f"{e['population_total']:,.0f}")
c[1].metric("In flooded cells", f"{e['population_in_flooded_cells_worst']:,.0f}")
c[2].metric("Lost ≥1 service", f"{e['population_lost_any_access_worst']:,.0f}")
c[3].metric("Cut off, not flooded", f"{e['population_cut_off_but_not_flooded_worst']:,.0f}",
            help="Indirect impact: people outside the flood whose routes are cut")
c[4].metric("Hospital time (pop-wtd)", f"{e['pw_hospital_time_flood_min']:.1f} min",
            delta=f"+{e['pw_hospital_time_flood_min'] - e['pw_hospital_time_base_min']:.1f} vs normal",
            delta_color="inverse")

tab_map, tab_ml, tab_eq, tab_int, tab_sens, tab_dl = st.tabs(
    ["🗺️ Map", "🤖 Models & SHAP", "⚖️ Inequality", "🛠️ Interventions", "🔬 Sensitivity", "⬇️ Data"])

with tab_map:
    col, cmap = LAYERS[layer_name]
    g = grid.reset_index(drop=True)
    centre = {"lat": g.geometry.centroid.y.mean(), "lon": g.geometry.centroid.x.mean()}
    fig = px.choropleth_map(g, geojson=g.__geo_interface__, locations=g.index, color=col,
                            color_continuous_scale=cmap, opacity=opacity, center=centre, zoom=11.3,
                            map_style=basemap, hover_data={"cell_id": True, col: ":.2f"},
                            height=620)
    if show_roads:
        fr = roads[roads["flooded_worst"] == 1]
        lats, lons = [], []
        for geom in fr.geometry:
            xs, ys = geom.xy
            lons += list(xs) + [None]
            lats += list(ys) + [None]
        fig.add_trace(go.Scattermap(lat=lats, lon=lons, mode="lines", line={"color": "#08306b", "width": 2},
                                    name="Flooded road"))
    if show_fac:
        sym = {"hospital": "#d62728", "school": "#1f77b4", "emergency": "#ff7f0e"}
        for t, colr in sym.items():
            s = fac[fac["type"] == t]
            fig.add_trace(go.Scattermap(lat=s.geometry.y, lon=s.geometry.x, mode="markers",
                                        marker={"size": 11, "color": colr}, name=t.title()))
    fig.update_layout(margin={"l": 0, "r": 0, "t": 0, "b": 0}, legend={"y": 0.99, "x": 0.01})
    st.plotly_chart(fig, use_container_width=True)

    st.subheader("Spatial clustering (LISA) of access loss")
    m = metrics["morans_i_access_loss"]
    st.write(f"Global Moran's I = **{m['I']:.3f}** (pseudo p = {m['p_sim']:.3f})")
    fig2 = px.choropleth_map(g, geojson=g.__geo_interface__, locations=g.index, color="lisa",
                             color_discrete_map=LISA_COLORS, center=centre, zoom=11, opacity=0.8,
                             map_style=basemap, height=450)
    fig2.update_layout(margin={"l": 0, "r": 0, "t": 0, "b": 0})
    st.plotly_chart(fig2, use_container_width=True)

with tab_ml:
    cv = T["cv_summary"]
    st.subheader("Model comparison")
    st.caption("Spatial-block CV is the honest estimate; random CV is optimistic because neighbouring "
               "cells share information.")
    fig = px.bar(cv, x="model", y="roc_auc_mean", color="cv", barmode="group", error_y="roc_auc_std",
                 range_y=[0.4, 1], labels={"roc_auc_mean": "ROC-AUC"})
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(cv.round(3), use_container_width=True)
    st.subheader(f"SHAP feature importance ({metrics['explained_model']})")
    s = T["shap_importance"].sort_values("mean_abs_shap")
    st.plotly_chart(px.bar(s, x="mean_abs_shap", y="feature", orientation="h"), use_container_width=True)

with tab_eq:
    st.subheader("Who carries the burden?")
    a, b, c3 = st.columns(3)
    a.metric("Gini of access loss", f"{q['gini_access_loss_popweighted']:.3f}")
    b.metric("Gini hospital time: normal → flood",
             f"{q['gini_baseline_hospital_time']:.2f} → {q['gini_flood_hospital_time']:.2f}")
    c3.metric("Concentration index (by deprivation)", f"{q['concentration_index_loss_by_deprivation']:.3f}",
              help="Positive = loss concentrated in more deprived areas")
    dq = T["deprivation_quintiles"]
    st.plotly_chart(px.bar(dq, x="group", y="mean_access_loss",
                           labels={"group": "Deprivation quintile (Q5 = most deprived)",
                                   "mean_access_loss": "Pop-weighted access loss (min)"}),
                    use_container_width=True)

with tab_int:
    st.subheader("Where would protecting roads restore the most hospital access?")
    iv = T["interventions"]
    if iv.empty:
        st.info("No flooded roads in the worst event.")
    else:
        st.plotly_chart(px.bar(iv.head(15), x="rank", y="benefit_min", hover_data=["cell_id", "n_edges_protected"],
                               labels={"benefit_min": "Reduction in pop-weighted time (min)"}),
                        use_container_width=True)
        st.dataframe(iv.round(3), use_container_width=True)
        st.caption("What-if screening: each candidate keeps all flooded roads in one grid cell open. "
                   "Not an engineering design.")

with tab_sens:
    st.subheader("How sensitive are results to assumptions?")
    sn = T["sensitivity_network"]
    st.plotly_chart(px.line(sn, x="edge_flood_share", y="pw_access_loss_min", color="flooded_speed_factor",
                            markers=True, labels={"edge_flood_share": "Design-flood threshold",
                                                  "pw_access_loss_min": "Pop-weighted access loss (min)"}),
                    use_container_width=True)
    st.dataframe(sn, use_container_width=True)
    st.markdown("**SAR water threshold vs flood extent**")
    st.dataframe(T["sensitivity_sar"], use_container_width=True)

with tab_dl:
    st.download_button("Grid results (GeoJSON)", (OUT / mode / "grid_results_wgs84.geojson").read_bytes(),
                       "urbanshield_grid_results.geojson")
    st.download_button("Run report (Markdown)", (OUT / mode / "report.md").read_bytes(), "urbanshield_report.md")
    st.download_button("Metrics (JSON)", (OUT / mode / "metrics.json").read_bytes(), "urbanshield_metrics.json")
