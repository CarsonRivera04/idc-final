"""Charts, hotspot overlap and dataset summary for the scored street network.

Usage: python src/scoring/eda.py [polylines.txt]   (one encoded polyline per line)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

CLEAN_DIR = PROJECT_ROOT / "data" / "clean"
SCORED_PATH = PROJECT_ROOT / "data" / "graph" / "processed" / "scored_edges_2263.parquet"
FIGURE_DIR = PROJECT_ROOT / "reports" / "figures"
STATS_PATH = PROJECT_ROOT / "reports" / "eda_stats.json"

BLUE, ORANGE, VIOLET, GREY = "#2a78d6", "#eb6834", "#4a3aa7", "#d9d8d4"
SCORES = {"C_score": "Crime", "T_score": "Crash", "Q_score": "Distance from parks/restrooms"}

# Used until a larger route corpus is supplied. Same three as routing.py.
SAMPLE_POLYLINES = [
    "o|ywFbykbMwRsMiE`MiGuEtD{KeOcL",
    "ws{wFn~kbMuV{PgCpHoJaHxBcHwByA}F`RiWgQ",
    "s}r~FbmavOoQPNl]}LDYaN",
]


def top_mask(values: np.ndarray) -> np.ndarray:
    """Boolean mask of the highest-scoring 10% of entries."""
    values = np.asarray(values)
    mask = np.zeros(len(values), dtype=bool)
    mask[np.argsort(values, kind="stable")[-max(1, len(values) // 10) :]] = True
    return mask


def top_decile_overlap(a: np.ndarray, b: np.ndarray) -> float:
    """Jaccard similarity of the top 10% of edges under each score."""
    top_a, top_b = top_mask(a), top_mask(b)
    return float((top_a & top_b).sum() / (top_a | top_b).sum())


def street_key(u: int, v: int, length: float) -> tuple:
    return (min(u, v), max(u, v), round(float(length), 1))


def unique_streets(edges: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Drop the reverse direction of each two-way street."""
    keys = pd.Series(
        [street_key(u, v, length) for (u, v, _), length in zip(edges.index, edges["length"])],
        index=edges.index,
    )
    return edges[~keys.duplicated()]


def in_coverage(encoded: str, nodes: gpd.GeoDataFrame, max_ft: float = 500.0) -> bool:
    """True if every polyline point lies within `max_ft` of a graph node.

    The snapper accepts any coordinate, so off-map routes must be filtered here.
    """
    from src.graph.map_match import decode_and_project_polyline

    points = decode_and_project_polyline(encoded)
    if points.empty:
        return False
    _, distances = nodes.sindex.nearest(points, return_all=False, return_distance=True)
    return bool(distances.max() <= max_ft)


def save(fig, name: str) -> None:
    fig.savefig(FIGURE_DIR / name, dpi=300, bbox_inches="tight")
    plt.close(fig)


def plot_overlap_map(streets: gpd.GeoDataFrame) -> None:
    crime, crash = top_mask(streets["C_score"]), top_mask(streets["T_score"])
    fig, ax = plt.subplots(figsize=(7, 11))
    streets.plot(ax=ax, color=GREY, linewidth=0.2)
    layers = [
        (crime & ~crash, BLUE, "Top 10% crime only"),
        (crash & ~crime, ORANGE, "Top 10% pedestrian crash only"),
        (crime & crash, VIOLET, "Both"),
    ]
    for mask, color, _ in layers:
        streets[mask].plot(ax=ax, color=color, linewidth=0.7)
    ax.legend(
        handles=[Line2D([], [], color=color, linewidth=3, label=label) for _, color, label in layers],
        loc="upper left",
        frameon=False,
    )
    ax.set_title("Crime and pedestrian-crash hotspots, Manhattan 2024–2025")
    ax.set_axis_off()
    save(fig, "hotspot_overlap_map.png")


def plot_correlation(corr: pd.DataFrame) -> None:
    cmap = LinearSegmentedColormap.from_list("diverging", [BLUE, "#f0efec", "#e34948"])
    labels = ["Crime", "Crash", "Parks/\nrestrooms"]
    fig, ax = plt.subplots(figsize=(5, 4.2))
    image = ax.imshow(corr.to_numpy(), cmap=cmap, vmin=-1, vmax=1)
    ax.set_xticks(range(3), labels)
    ax.set_yticks(range(3), labels)
    for row in range(3):
        for col in range(3):
            value = corr.iat[row, col]
            ink = "white" if abs(value) > 0.6 else "black"
            ax.text(col, row, f"{value:.2f}", ha="center", va="center", color=ink)
    ax.set_title("Correlation between street penalties")
    fig.colorbar(image, ax=ax, label="Pearson r")
    save(fig, "score_correlation.png")


def plot_distributions(streets: gpd.GeoDataFrame) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.2), sharey=True)
    for ax, (column, label) in zip(axes, SCORES.items()):
        ax.hist(streets[column], bins=20, range=(0, 1), color=BLUE, edgecolor="white")
        ax.set_title(label, fontsize=10)
        ax.set_xlabel("Penalty (higher is worse)")
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("Street segments")
    save(fig, "score_distributions.png")


def strava_exposure(polylines: list[str]) -> dict:
    """Share of route length on top-10% crash streets, against the whole network."""
    from src.graph.map_match import snap_strava_to_graph
    from src.routing.routing import DijkstraRouter, extract_route_edges

    router = DijkstraRouter()
    streets = unique_streets(router.edges_gdf)
    top = top_mask(streets["T_score"])
    hot = {
        street_key(u, v, length)
        for (u, v, _), length in zip(streets.index[top], streets["length"][top])
    }
    route_length = hot_length = 0.0
    used = skipped = 0
    for polyline_text in polylines:
        if not in_coverage(polyline_text, router.nodes_gdf):
            print("Skipped a route: it leaves the street network.")
            skipped += 1
            continue
        try:
            nodes = snap_strava_to_graph(router.G, polyline_text)["original_snapped_nodes"]
            route = extract_route_edges(router.G, nodes, "length")
        except Exception as error:  # one bad route must not sink the summary
            print(f"Skipped a route: {error}")
            skipped += 1
            continue
        used += 1
        for u, v, length in zip(route["u"], route["v"], route["length"]):
            route_length += length
            hot_length += length if street_key(u, v, length) in hot else 0.0
    if route_length == 0:
        raise RuntimeError("No route could be snapped to the graph.")
    return {
        "routes_used": used,
        "routes_skipped": skipped,
        "route_share_on_top_crash_streets": hot_length / route_length,
        "network_share_on_top_crash_streets": float(streets["length"][top].sum() / streets["length"].sum()),
    }


def plot_strava(exposure: dict) -> None:
    values = [
        100 * exposure["network_share_on_top_crash_streets"],
        100 * exposure["route_share_on_top_crash_streets"],
    ]
    labels = ["All Manhattan\nwalk network", f"Strava routes\n(n = {exposure['routes_used']})"]
    fig, ax = plt.subplots(figsize=(5, 3.8))
    bars = ax.bar(labels, values, color=BLUE, width=0.5)
    ax.bar_label(bars, fmt="%.1f%%", padding=2)
    ax.set_ylabel("Length on top-10% crash streets (%)")
    ax.set_title("Exposure to pedestrian-crash hotspots")
    ax.spines[["top", "right"]].set_visible(False)
    ax.margins(y=0.15)
    save(fig, "strava_crash_exposure.png")


def near_network(
    points: gpd.GeoDataFrame, streets: gpd.GeoDataFrame, radius: float = 150.0
) -> np.ndarray:
    """Mask of points close enough to a street to count toward its score."""
    point_idx, _ = streets.sindex.query(points.geometry, predicate="dwithin", distance=radius)
    mask = np.zeros(len(points), dtype=bool)
    mask[point_idx] = True
    return mask


def dataset_summary(streets: gpd.GeoDataFrame) -> dict:
    crime = gpd.read_parquet(CLEAN_DIR / "crime_points.parquet")
    crashes = gpd.read_parquet(CLEAN_DIR / "crash_points.parquet")
    # The download bbox reaches other boroughs; report only what is on the network.
    crime_used = crime[near_network(crime, streets)]
    crashes_used = crashes[near_network(crashes, streets)]
    return {
        "downloaded_rows_in_bbox": {
            "crime": len(crime),
            "crashes": len(crashes),
            "parks": len(gpd.read_parquet(CLEAN_DIR / "parks.parquet")),
            "restrooms": len(gpd.read_parquet(CLEAN_DIR / "restrooms.parquet")),
        },
        "within_150ft_of_manhattan_network": {
            "crime": len(crime_used),
            "crashes": len(crashes_used),
            "pedestrians_injured": int(crashes_used["injured"].sum()),
            "pedestrians_killed": int(crashes_used["killed"].sum()),
        },
        "offense_mix": crime_used["offense"].value_counts().to_dict(),
    }


def main() -> None:
    polylines = SAMPLE_POLYLINES
    if len(sys.argv) > 1:
        lines = Path(sys.argv[1]).read_text(encoding="utf-8").splitlines()
        polylines = [line.strip() for line in lines if line.strip()]

    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    edges = gpd.read_parquet(SCORED_PATH)
    streets = unique_streets(edges)
    corr = streets[list(SCORES)].corr()
    crime, crash = top_mask(streets["C_score"]), top_mask(streets["T_score"])
    exposure = strava_exposure(polylines)

    plot_overlap_map(streets)
    plot_correlation(corr)
    plot_distributions(streets)
    plot_strava(exposure)

    stats = dataset_summary(streets) | {
        "directed_edges": len(edges),
        "unique_streets": len(streets),
        "crime_crash_top_decile_jaccard": top_decile_overlap(streets["C_score"], streets["T_score"]),
        "share_of_top_crime_streets_also_top_crash": float((crime & crash).sum() / crime.sum()),
        "correlation": corr.round(3).to_dict(),
        "mean_scores": streets[list(SCORES)].mean().round(3).to_dict(),
        "share_zero": {c: round(float((streets[c] == 0).mean()), 3) for c in ("C_score", "T_score")},
        "strava": exposure,
    }
    STATS_PATH.write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
