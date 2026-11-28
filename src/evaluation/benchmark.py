"""Run every route model over the test corpus, then sweep lambda for Right-of-Way.

Usage:
    python src/evaluation/benchmark.py        # all routes
    python src/evaluation/benchmark.py 10     # first 10 routes, for a quick test
"""
import csv
import sys
from pathlib import Path

import geopandas as gpd
import networkx as nx
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.evaluation.metrics import evaluate_route, route_length_ft
from src.evaluation.plots import make_all_plots
from src.graph.map_match import decode_and_project_polyline, snap_strava_to_graph
from src.routing.routing import DijkstraRouter, extract_route_edges

ROUTES_PATH = PROJECT_ROOT / "data" / "corpus" / "routes.csv"
CLEAN_DIR = PROJECT_ROOT / "data" / "clean"
SCORED_PATH = PROJECT_ROOT / "data" / "graph" / "processed" / "scored_edges_2263.parquet"
OUTPUT_DIR = PROJECT_ROOT / "reports" / "benchmark"

# same default lambda as the Streamlit app
MAIN_LAMBDA = 1.5
SWEEP_LAMBDAS = [0.0, 0.5, 1.0, 1.5, 2.0, 3.0, 5.0]
METRIC_COLUMNS = ["length_km", "crime_per_km", "crash_per_km", "qol_pct", "composite", "detour_pct"]
MAIN_MODELS = ["B1_Strava", "B2_Shortest", "B3_Happy_Only", "Ours_RightOfWay"]
ABLATION_MODELS = ["B4_Crime_Only", "B5_Traffic_Only", "Ours_RightOfWay"]


def load_routes(limit=None):
    if not ROUTES_PATH.exists():
        sys.exit(f"Missing {ROUTES_PATH}. Run src/corpus/fetch_routes.py first.")
    with open(ROUTES_PATH, newline="", encoding="utf-8") as f:
        routes = list(csv.DictReader(f))
    if limit:
        routes = routes[:limit]
    return routes


def load_points(name):
    path = CLEAN_DIR / f"{name}.parquet"
    if not path.exists():
        sys.exit(f"Missing {path}. Run src/scoring/ingest.py first.")
    return gpd.read_parquet(path).to_crs("EPSG:2263")


def in_coverage(encoded, nodes_gdf, max_ft=500.0):
    # same check as in_coverage in Noah's eda.py: every point must be within 500 ft of a graph node
    points = decode_and_project_polyline(encoded)
    if points.empty:
        return False
    _, distances = nodes_gdf.sindex.nearest(points, return_all=False, return_distance=True)
    return bool(distances.max() <= max_ft)


def snap_routes(router, routes):
    # snap every polyline once so the main run and the sweep use the same waypoints
    snapped = []
    for route in routes:
        if not in_coverage(route["polyline"], router.nodes_gdf):
            print(f"Skipped {route['route_id']}: leaves the Manhattan street network")
            continue
        try:
            result = snap_strava_to_graph(router.G, route["polyline"])
        except (ValueError, nx.NetworkXException) as error:
            print(f"Skipped {route['route_id']}: {error}")
            continue
        # Google can end a loop at another entrance of the same place, so split those loops into 3 legs here
        path = result["original_snapped_nodes"]
        if route["kind"] == "loop" and len(result["waypoints"]) == 2 and len(path) >= 6:
            result["waypoints"] = [path[0], path[len(path) // 3], path[(2 * len(path)) // 3], path[-1]]
        if len(set(result["waypoints"])) < 2:
            print(f"Skipped {route['route_id']}: snapped to a single graph node")
            continue
        snapped.append({"route_id": route["route_id"], "kind": route["kind"], **result})
    print(f"Using {len(snapped)} of {len(routes)} routes")
    return snapped


def stitch(graph, waypoints, weight):
    # route each leg between waypoints and join them into one node list
    path = []
    for start, end in zip(waypoints[:-1], waypoints[1:]):
        leg = nx.shortest_path(graph, start, end, weight=weight)
        path.extend(leg if not path else leg[1:])
    return path


def run_main_benchmark(router, snapped, crime, crash):
    rows = []
    for number, route in enumerate(snapped, start=1):
        results = router.route_from_waypoints(
            route["waypoints"], route["original_snapped_nodes"], lam=MAIN_LAMBDA
        )
        shortest_ft = route_length_ft(results["B2_Shortest"]["edges_gdf"])
        for model, result in results.items():
            row = {"route_id": route["route_id"], "kind": route["kind"], "model": model}
            row.update(evaluate_route(result["edges_gdf"], crime, crash, shortest_ft))
            rows.append(row)
        print(f"Main benchmark: {number}/{len(snapped)} routes done")
    return pd.DataFrame(rows)


def summarize(route_metrics):
    # average of each metric per model across all routes
    summary = route_metrics.groupby("model")[METRIC_COLUMNS].mean()
    summary["routes"] = route_metrics.groupby("model")["route_id"].count()
    order = [m for m in MAIN_MODELS + ABLATION_MODELS if m in summary.index]
    return summary.loc[list(dict.fromkeys(order))]


def run_lambda_sweep(router, snapped, crime, crash):
    # the shortest route does not depend on lambda, so score it once per route
    shortest = {}
    for route in snapped:
        nodes = stitch(router.G, route["waypoints"], "cost_shortest")
        edges = extract_route_edges(router.G, nodes, "cost_shortest")
        shortest_ft = route_length_ft(edges)
        shortest[route["route_id"]] = (shortest_ft, evaluate_route(edges, crime, crash, shortest_ft))

    rows = []
    for lam in SWEEP_LAMBDAS:
        # costs are recomputed once per lambda, not once per route
        router.compute_edge_costs(lam=lam)
        for route in snapped:
            shortest_ft, base = shortest[route["route_id"]]
            nodes = stitch(router.G, route["waypoints"], "cost_row")
            edges = extract_route_edges(router.G, nodes, "cost_row")
            ours = evaluate_route(edges, crime, crash, shortest_ft)
            rows.append({
                "lambda": lam,
                "route_id": route["route_id"],
                "detour_pct": ours["detour_pct"],
                "crime_per_km": ours["crime_per_km"],
                "crash_per_km": ours["crash_per_km"],
                "composite": ours["composite"],
                "shortest_crime_per_km": base["crime_per_km"],
                "shortest_crash_per_km": base["crash_per_km"],
                "shortest_composite": base["composite"],
            })
        print(f"Lambda sweep: lambda = {lam} done")
    return pd.DataFrame(rows)


def summarize_sweep(sweep):
    means = sweep.groupby("lambda").mean(numeric_only=True)
    result = pd.DataFrame(index=means.index)
    result["detour_pct"] = means["detour_pct"]
    # ratio of the averages, so routes with zero incidents do not cause a divide by zero
    result["crime_reduction_pct"] = 100.0 * (1.0 - means["crime_per_km"] / means["shortest_crime_per_km"])
    result["crash_reduction_pct"] = 100.0 * (1.0 - means["crash_per_km"] / means["shortest_crash_per_km"])
    result["composite_gain"] = means["composite"] - means["shortest_composite"]
    return result


def markdown_table(df, index_name):
    # simple markdown table so the numbers can be pasted into the slides
    header = [index_name] + list(df.columns)
    lines = ["| " + " | ".join(header) + " |", "|" + " --- |" * len(header)]
    for index, row in df.iterrows():
        cells = [str(index)]
        for column, value in row.items():
            # route counts are whole numbers, everything else gets 2 decimals
            cells.append(str(int(value)) if column == "routes" else f"{value:.2f}")
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def write_report(summary, sweep_summary):
    text = [
        "# Benchmark results",
        "",
        f"Main comparison and ablation use lambda = {MAIN_LAMBDA}. Values are averages over all routes.",
        "",
        "## Main comparison",
        "",
        markdown_table(summary.loc[[m for m in MAIN_MODELS if m in summary.index]], "model"),
        "",
        "## Ablation",
        "",
        markdown_table(summary.loc[[m for m in ABLATION_MODELS if m in summary.index]], "model"),
        "",
        "## Lambda sensitivity (Right-of-Way vs. shortest path)",
        "",
        markdown_table(sweep_summary, "lambda"),
        "",
    ]
    (OUTPUT_DIR / "results.md").write_text("\n".join(text), encoding="utf-8")


def main():
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else None
    if not SCORED_PATH.exists():
        print("WARNING: scored edges not found, so the router uses random scores. Results are not real.")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    router = DijkstraRouter()
    crime = load_points("crime_points")
    crash = load_points("crash_points")
    snapped = snap_routes(router, load_routes(limit))
    if not snapped:
        sys.exit("No routes could be used.")

    route_metrics = run_main_benchmark(router, snapped, crime, crash)
    route_metrics.to_csv(OUTPUT_DIR / "route_metrics.csv", index=False)
    summary = summarize(route_metrics)
    summary.to_csv(OUTPUT_DIR / "summary.csv")

    sweep = run_lambda_sweep(router, snapped, crime, crash)
    sweep.to_csv(OUTPUT_DIR / "lambda_sweep_routes.csv", index=False)
    sweep_summary = summarize_sweep(sweep)
    sweep_summary.to_csv(OUTPUT_DIR / "lambda_sweep.csv")

    write_report(summary, sweep_summary)
    make_all_plots(summary, sweep_summary)
    print(f"Saved tables to {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
