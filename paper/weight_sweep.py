"""Weight sensitivity table: rerun Right-of-Way at lambda 1.5 with other weights.

Usage (from the repo root): python paper/weight_sweep.py default,equal,crime_heavy,crash_heavy,comfort_heavy
"""
import sys
from pathlib import Path

# run from anywhere: put the repo root on the import path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import os
os.chdir(ROOT)
import json
import geopandas as gpd
from src.routing.routing import DijkstraRouter, extract_route_edges
from src.evaluation.benchmark import load_routes, snap_routes, stitch
from src.evaluation.metrics import evaluate_route, route_length_m
configs = {"default": (0.40, 0.35, 0.25), "equal": (1/3, 1/3, 1/3), "crime_heavy": (0.6, 0.2, 0.2), "crash_heavy": (0.2, 0.6, 0.2), "comfort_heavy": (0.2, 0.2, 0.6)}
which = sys.argv[1].split(",")
router = DijkstraRouter()
crime = gpd.read_parquet("data/clean/crime_points.parquet").to_crs("EPSG:2263")
crash = gpd.read_parquet("data/clean/crash_points.parquet").to_crs("EPSG:2263")
snapped = snap_routes(router, load_routes())
base = {}
for r in snapped:
    nodes = stitch(router.G, r["waypoints"], "cost_shortest"); e = extract_route_edges(router.G, nodes, "cost_shortest")
    L = route_length_m(e); base[r["route_id"]] = (L, evaluate_route(e, crime, crash, L))
out = {}
for name in which:
    wc, wt, wq = configs[name]
    router.compute_edge_costs(lam=1.5, w_c=wc, w_t=wt, w_q=wq)
    rows = []
    for r in snapped:
        nodes = stitch(router.G, r["waypoints"], "cost_row"); e = extract_route_edges(router.G, nodes, "cost_row")
        L, b = base[r["route_id"]]; rows.append((evaluate_route(e, crime, crash, L), b))
    n = len(rows); mean = lambda k, i: sum(x[i][k] for x in rows) / n
    out[name] = {"crime_red": 100*(1-mean("crime_per_km",0)/mean("crime_per_km",1)), "crash_red": 100*(1-mean("crash_per_km",0)/mean("crash_per_km",1)),
                 "qol": mean("qol_pct",0), "qol_short": mean("qol_pct",1), "composite": mean("composite",0), "detour": mean("detour_pct",0)}
    print(name, {k: round(v, 2) for k, v in out[name].items()}, flush=True)
