"""Make the case study figure (paper/figures/case_study.pdf) for routes P071 and P138.

Usage (from the repo root): python paper/make_case_study.py
"""
import sys
from pathlib import Path

# run from anywhere: put the repo root on the import path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import os
os.chdir(ROOT)
import csv, time
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from src.routing.routing import DijkstraRouter
from src.evaluation.benchmark import snap_routes
from src.evaluation.metrics import evaluate_route, route_length_m
import geopandas as gpd

plt.rcParams.update({"font.family": "serif", "font.serif": ["DejaVu Serif"], "font.size": 7, "pdf.fonttype": 42})
router = DijkstraRouter()
rows = {r["route_id"]: r for r in csv.DictReader(open("data/corpus/routes.csv", encoding="utf-8"))}
crime = gpd.read_parquet("data/clean/crime_points.parquet").to_crs("EPSG:2263")
crash = gpd.read_parquet("data/clean/crash_points.parquet").to_crs("EPSG:2263")
picks = [("P071", "(a) Port Authority to Hudson Yards"), ("P138", "(b) Broadway, 125th St to 96th St")]
fig, axes = plt.subplots(1, 2, figsize=(3.4, 2.9))
for ax, (rid, title) in zip(axes, picks):
    snapped = snap_routes(router, [rows[rid]])[0]
    res = router.route_from_waypoints(snapped["waypoints"], snapped["original_snapped_nodes"], lam=1.5)
    b2 = route_length_m(res["B2_Shortest"]["edges_gdf"])
    for m in ("B1_Strava", "B2_Shortest", "Ours_RightOfWay"):
        e = evaluate_route(res[m]["edges_gdf"], crime, crash, b2)
        print(rid, m, {k: round(v, 2) for k, v in e.items()})
    ours = res["Ours_RightOfWay"]["edges_gdf"]
    allr = gpd.GeoDataFrame(geometry=list(ours.geometry) + list(res["B2_Shortest"]["edges_gdf"].geometry) + list(res["B1_Strava"]["edges_gdf"].geometry), crs=ours.crs)
    minx, miny, maxx, maxy = allr.total_bounds
    pad = 0.18 * max(maxx - minx, maxy - miny)
    box = (minx - pad, miny - pad, maxx + pad, maxy + pad)
    bg = router.edges_gdf.cx[box[0]:box[2], box[1]:box[3]]
    hot = bg[(0.40 * bg["C_score"] + 0.35 * bg["T_score"] + 0.25 * bg["Q_score"]) > 0.55]
    bg.plot(ax=ax, color="#d9d8d4", linewidth=0.3, rasterized=True)
    hot.plot(ax=ax, color="#c9a0dc", linewidth=1.0, rasterized=True)
    res["B1_Strava"]["edges_gdf"].plot(ax=ax, color="#555555", linewidth=1.0, linestyle=":")
    res["B2_Shortest"]["edges_gdf"].plot(ax=ax, color="#d62728", linewidth=2.2)
    ours.plot(ax=ax, color="#E08A00", linewidth=1.3)
    ax.set_xlim(box[0], box[2]); ax.set_ylim(box[1], box[3]); ax.set_aspect("equal"); ax.set_axis_off()
    ax.set_title(title, fontsize=6.5)
handles = [Line2D([], [], color="#E08A00", lw=1.5, label="Right-of-Way"), Line2D([], [], color="#d62728", lw=2.2, label="Shortest path"),
           Line2D([], [], color="#555555", lw=1, ls=":", label="Original (Google)"), Line2D([], [], color="#c9a0dc", lw=1.2, label="High-penalty street")]
fig.legend(handles=handles, loc="lower center", ncol=2, frameon=False, fontsize=6.5)
fig.subplots_adjust(left=0.01, right=0.99, top=0.93, bottom=0.17, wspace=0.05)
fig.savefig("paper/figures/case_study.pdf", dpi=300)
