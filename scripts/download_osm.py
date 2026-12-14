"""Download Dhaka's drivable roads and key facilities from OpenStreetMap.

Uses the bounding box and projected CRS in config/config.yaml.

Writes: data/raw/osm_roads.graphml
        data/raw/osm_facilities.gpkg

Usage:  python scripts/download_osm.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import networkx as nx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from urbanshield.accessibility.osm_loader import load_facilities, load_road_graph
from urbanshield.config import load_config


def main():
    cfg = load_config()
    bbox = cfg["study_area"]["bbox"]
    crs = cfg["study_area"]["crs_projected"]
    out = ROOT / "data" / "raw"
    out.mkdir(parents=True, exist_ok=True)

    print(f"Downloading roads for bbox {bbox} (this can take several minutes)...", flush=True)
    G = load_road_graph(bbox, crs)
    nx.write_graphml(G, out / "osm_roads.graphml")
    km = sum(d["length"] for _, _, d in G.edges(data=True)) / 1000
    print(f"Roads: {G.number_of_nodes():,} nodes, {G.number_of_edges():,} segments, {km:,.0f} km")

    print("Downloading facilities...", flush=True)
    fac = load_facilities(bbox, crs)
    fac.to_file(out / "osm_facilities.gpkg", driver="GPKG")
    for kind, n in fac["type"].value_counts().items():
        print(f"  {kind}: {n}")
    print(f"Saved to {out}")
    print("OSM is incomplete in places: compare the hospital count with an official list.")


if __name__ == "__main__":
    main()
