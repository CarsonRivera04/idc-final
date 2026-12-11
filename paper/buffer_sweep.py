"""Buffer size sensitivity table: rescore crime and crashes with other buffer sizes and rerun at lambda 1.5.

Usage (from the repo root): python paper/buffer_sweep.py 75,150,300
"""
import sys
from pathlib import Path

# run from anywhere: put the repo root on the import path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import os
os.chdir(ROOT)
import geopandas as gpd, numpy as np
from src.routing.routing import DijkstraRouter, extract_route_edges
from src.evaluation.benchmark import load_routes, snap_routes, stitch
from src.evaluation.metrics import evaluate_route, route_length_m
from src.scoring import score_edges as se
radii = [float(x) for x in sys.argv[1].split(",")]
router = DijkstraRouter()
edges = gpd.read_parquet(se.EDGES_PATH)
crime = gpd.read_parquet("data/clean/crime_points.parquet").to_crs(edges.crs)
crash = gpd.read_parquet("data/clean/crash_points.parquet").to_crs(edges.crs)
snapped = snap_routes(router, load_routes())
base = {}
for r in snapped:
    nodes = stitch(router.G, r["waypoints"], "cost_shortest"); e = extract_route_edges(router.G, nodes, "cost_shortest")
    L = route_length_m(e); base[r["route_id"]] = (L, evaluate_route(e, crime, crash, L))
for radius in radii:
    # rescore crime and crash with a different buffer, keep the comfort score as is
    c = se.normalize_p95(se.incident_density(edges, crime, radius))
    t = se.normalize_p95(se.incident_density(edges, crash, radius))
    lookup = {k: (ci, ti) for k, ci, ti in zip(edges.index, c, t)}
    for u, v, k, d in router.G.edges(keys=True, data=True):
        d["C_score"], d["T_score"] = lookup[(u, v, k)]
    router.compute_edge_costs(lam=1.5)
    rows = []
    for r in snapped:
        nodes = stitch(router.G, r["waypoints"], "cost_row"); e = extract_route_edges(router.G, nodes, "cost_row")
        L, b = base[r["route_id"]]; rows.append((evaluate_route(e, crime, crash, L), b))
    n = len(rows); mean = lambda key, i: sum(x[i][key] for x in rows) / n
    print(radius, "crime_red %.2f crash_red %.2f detour %.2f" % (100*(1-mean("crime_per_km",0)/mean("crime_per_km",1)), 100*(1-mean("crash_per_km",0)/mean("crash_per_km",1)), mean("detour_pct",0)), flush=True)
