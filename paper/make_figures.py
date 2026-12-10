"""Make the three Data and Analysis figures for the report.

Usage (from the repo root, after the README pipeline steps):
    python paper/make_figures.py
Writes paper/figures/*.pdf and prints the numbers quoted in the report.
"""
import sys, csv, json
from pathlib import Path

# run from anywhere: put the repo root on the import path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import os
os.chdir(ROOT)
import numpy as np, pandas as pd, geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from src.scoring.score_edges import incident_density, near_network, BUFFER_FT
from src.scoring.eda import top_mask, unique_streets
from src.graph.map_match import decode_and_project_polyline

plt.rcParams.update({"font.family": "serif", "font.serif": ["DejaVu Serif"], "font.size": 8, "axes.titlesize": 8,
                     "axes.labelsize": 8, "legend.fontsize": 7, "xtick.labelsize": 7, "ytick.labelsize": 7, "pdf.fonttype": 42})
BLUE, ORANGE, VIOLET, GREY, INK = "#2a78d6", "#e08a00", "#4a3aa7", "#d9d8d4", "#222222"
OUT = "paper/figures/"
stats = {}

edges = gpd.read_parquet("data/graph/osmnx/manhattan_edges_2263.parquet")
nodes = gpd.read_parquet("data/graph/osmnx/manhattan_nodes_2263.parquet")
scored = gpd.read_parquet("data/graph/processed/scored_edges_2263.parquet")
crime = gpd.read_parquet("data/clean/crime_points.parquet").to_crs(edges.crs)
crash = gpd.read_parquet("data/clean/crash_points.parquet").to_crs(edges.crs)
stats["nodes"], stats["directed_edges"] = len(nodes), len(edges)
streets = unique_streets(scored)
stats["unique_streets"] = len(streets)
stats["network_km"] = float(streets["length"].sum() / 1000)
stats["crime_near"] = int(near_network(crime, edges).sum())
stats["crash_near"] = int(near_network(crash, edges).sum())
cn = crash[near_network(crash, edges)]
stats["ped_injured_near"], stats["ped_killed_near"] = int(cn["injured"].sum()), int(cn["killed"].sum())

# figure 1: raw incident density per street, shown per acre so the numbers are readable
ACRE = 43560.0
fig, ax = plt.subplots(figsize=(3.3, 1.9))
for name, pts, color in (("Crime", crime, BLUE), ("Pedestrian crash", crash, ORANGE)):
    d = incident_density(edges, pts) * ACRE
    nz = d[d > 0]
    p95 = np.percentile(nz, 95)
    stats[f"{name}_zero_share"] = float((d == 0).mean())
    stats[f"{name}_p95"] = float(p95); stats[f"{name}_max_over_p95"] = float(nz.max() / p95)
    stats[f"{name}_median_nz"] = float(np.median(nz))
    ax.hist(np.log10(nz), bins=40, histtype="step", linewidth=1.4, color=color,
            label=f"{name} ({100*(d==0).mean():.0f}% of edges are 0)")
    ax.axvline(np.log10(p95), color=color, linestyle="--", linewidth=1)
ax.set_xlabel("Weighted incidents per acre of buffer (log$_{10}$ scale)")
ax.set_ylabel("Street edges (nonzero)")
ax.legend(frameon=False, loc="upper left")
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout(pad=0.3)
fig.savefig(OUT + "density_distribution.pdf"); plt.close(fig)

# figure 2: map of the top 10% crime and crash streets
c_top, t_top = top_mask(streets["C_score"].to_numpy()), top_mask(streets["T_score"].to_numpy())
stats["share_top_crime_also_top_crash"] = float((c_top & t_top).sum() / c_top.sum())
stats["corr"] = streets[["C_score", "T_score", "Q_score"]].corr().round(3).to_dict()
fig, ax = plt.subplots(figsize=(3.3, 3.7))
streets.plot(ax=ax, color=GREY, linewidth=0.15, rasterized=True)
layers = [(c_top & ~t_top, BLUE, "Top 10% crime only"), (t_top & ~c_top, ORANGE, "Top 10% crash only"), (c_top & t_top, VIOLET, "Both")]
for mask, color, _ in layers:
    streets[mask].plot(ax=ax, color=color, linewidth=0.45, rasterized=True)
ax.legend(handles=[Line2D([], [], color=c, linewidth=2.5, label=l) for _, c, l in layers], loc="upper left", frameon=False)
ax.set_axis_off()
fig.tight_layout(pad=0.1)
fig.savefig(OUT + "hotspot_overlap_map.pdf", dpi=300); plt.close(fig)

# figure 3: length of the Google test routes
rows = list(csv.DictReader(open("data/corpus/routes.csv", encoding="utf-8")))
info = []
for r in rows:
    pts = decode_and_project_polyline(r["polyline"])
    _, dist = nodes.sindex.nearest(pts, return_all=False, return_distance=True)
    info.append({"kind": r["kind"], "km": float(r["distance_m"]) / 1000, "points": len(pts),
                 "gap_ft": float(pts.iloc[0].distance(pts.iloc[-1])), "covered": bool(dist.max() <= 500)})
info = pd.DataFrame(info)
stats["routes"] = len(info); stats["covered"] = int(info.covered.sum())
for k in ("point", "loop"):
    sub = info[info.kind == k]
    stats[f"{k}_n"] = len(sub); stats[f"{k}_km_median"] = float(sub.km.median()); stats[f"{k}_km_range"] = [float(sub.km.min()), float(sub.km.max())]
    stats[f"{k}_points_median"] = float(sub.points.median())
loops = info[info.kind == "loop"]
stats["loops_gap_over_500"] = int((loops.gap_ft >= 500).sum()); stats["loop_gap_max"] = float(loops.gap_ft.max())
stats["points_per_km_median"] = float((info.points / info.km).median())
fig, ax = plt.subplots(figsize=(3.3, 1.8))
bins = np.arange(0, 6.25, 0.25)
ax.hist([info[info.kind == "point"].km, info[info.kind == "loop"].km], bins=bins, stacked=True,
        color=[BLUE, ORANGE], edgecolor="white", linewidth=0.5,
        label=[f"One-way walks (n={stats['point_n']})", f"Loops (n={stats['loop_n']})"])
ax.set_xlabel("Google walking distance (km)"); ax.set_ylabel("Routes")
ax.legend(frameon=False); ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout(pad=0.3)
fig.savefig(OUT + "corpus_lengths.pdf"); plt.close(fig)

print(json.dumps(stats, indent=1, default=float))
