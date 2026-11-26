"""Edge-case checks on the scored graph and the routes built from it."""
from __future__ import annotations

import sys
from pathlib import Path

import geopandas as gpd
import networkx as nx
import numpy as np
import polyline
from shapely.geometry import Point, box

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.routing.routing import DijkstraRouter
from src.scoring.eda import SAMPLE_POLYLINES, in_coverage
from src.scoring.score_edges import CLEAN_DIR, EDGES_PATH, OUTPUT_PATH

SCORES = ["C_score", "T_score", "Q_score"]

# (lat, lon) paths covering the cases the plan calls out
CASES = {
    "Central Park loop": [(40.7680, -73.9747), (40.7736, -73.9712), (40.7794, -73.9680),
                          (40.7755, -73.9745), (40.7680, -73.9747)],
    "Brooklyn Bridge approach": [(40.7127, -74.0048), (40.7080, -73.9990)],
    "Marble Hill": [(40.8762, -73.9103), (40.8745, -73.9140)],
    "Outside Manhattan, short (Brooklyn)": [(40.6700, -73.9500), (40.6750, -73.9400)],
    "Outside Manhattan, long (Brooklyn)": [(40.6900, -73.9900), (40.7000, -73.9200)],
}

# rough (lon_min, lat_min, lon_max, lat_max) boxes
ISLANDS = {
    "Roosevelt Island": (-73.961, 40.749, -73.940, 40.773),
    "Randalls/Wards Island": (-73.933, 40.779, -73.912, 40.802),
    "Governors Island": (-74.030, 40.683, -74.008, 40.695),
}


def report(ok: bool, text: str) -> None:
    print(f"{'PASS' if ok else 'FAIL'}  {text}")


def area_summary(name: str, edges: gpd.GeoDataFrame) -> None:
    if edges.empty:
        print(f"INFO  {name}: no edges")
        return
    means = ", ".join(f"{c}={edges[c].mean():.3f}" for c in SCORES)
    print(f"INFO  {name}: {len(edges):,} edges, {means}")


def check_scores() -> None:
    raw = gpd.read_parquet(EDGES_PATH)
    scored = gpd.read_parquet(OUTPUT_PATH)
    values = scored[SCORES]
    report(scored.index.equals(raw.index), f"index matches unscored edges ({len(scored):,} rows)")
    report(not values.isna().any().any(), "no NaN scores")
    report(bool(((values >= 0) & (values <= 1)).all().all()), "all scores within [0, 1]")
    for column in ("C_score", "T_score"):
        print(f"INFO  share of edges with {column} == 0: {(scored[column] == 0).mean():.1%}")

    midpoints = scored.geometry.interpolate(0.5, normalized=True)
    parks = gpd.read_parquet(CLEAN_DIR / "parks.parquet")
    central = parks[parks["name"] == "Central Park"].union_all()
    in_park = scored[midpoints.within(central)]
    report(len(in_park) > 0 and in_park["Q_score"].max() < 0.01, "Central Park paths have Q near 0")

    area_summary("whole network", scored)
    area_summary("Central Park", in_park)
    if "bridge" in scored:
        area_summary("bridge-tagged edges", scored[scored["bridge"].notna()])
    lonlat = midpoints.to_crs("EPSG:4326")
    for name, bounds in ISLANDS.items():
        area_summary(name, scored[lonlat.within(box(*bounds))])


def densify(path: list[tuple[float, float]], steps: int = 10) -> list[tuple[float, float]]:
    """Add points along each leg, as a recorded GPS track would have."""
    out = [path[0]]
    for (lat1, lon1), (lat2, lon2) in zip(path[:-1], path[1:]):
        out += [
            (lat1 + (lat2 - lat1) * i / steps, lon1 + (lon2 - lon1) * i / steps)
            for i in range(1, steps + 1)
        ]
    return out


def check_routes() -> None:
    router = DijkstraRouter()
    components = nx.number_strongly_connected_components(router.G)
    report(components == 1, f"graph is strongly connected ({components} component(s))")

    cases = CASES | {"Central Park loop, dense": densify(CASES["Central Park loop"])}
    for name, path in cases.items():
        points = gpd.GeoSeries(
            [Point(lon, lat) for lat, lon in path], crs="EPSG:4326"
        ).to_crs("EPSG:2263")
        farthest = float(
            max(router.nodes_gdf.distance(point).min() for point in points)
        )
        try:
            routes = router.route_from_polyline(polyline.encode(path), lam=1.5)
            length = routes["Ours_RightOfWay"]["edges_gdf"]["length"].sum()
            print(f"INFO  {name}: routed {length:,.0f} ft, farthest point {farthest:,.0f} ft from a node")
        except Exception as error:
            print(f"INFO  {name}: raised {type(error).__name__}: {error}")

    for number, encoded in enumerate(SAMPLE_POLYLINES, 1):
        if not in_coverage(encoded, router.nodes_gdf):
            print(f"INFO  sample {number}: leaves the street network, skipped")
            continue
        for lam in (0.0, 1.5, 5.0):
            routes = router.route_from_polyline(encoded, lam=lam)
            shortest = routes["B2_Shortest"]["edges_gdf"]["length"].sum()
            ours = routes["Ours_RightOfWay"]["edges_gdf"]["length"].sum()
            text = f"sample {number}, lam={lam}: shortest {shortest:,.0f} ft, ours {ours:,.0f} ft"
            if lam == 0.0:
                report(bool(np.isclose(shortest, ours)), text)
            else:
                print(f"INFO  {text} ({ours / shortest - 1:+.1%})")


if __name__ == "__main__":
    check_scores()
    check_routes()
