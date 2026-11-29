"""Standard route metrics used to compare Right-of-Way with the baselines.

Every function takes the edges_gdf that DijkstraRouter returns for one route
(one row per street edge walked). The geometry is EPSG:2263 (feet), but OSMnx
always stores the "length" column in meters.
"""
import geopandas as gpd
import numpy as np

# same 150 ft buffer Noah uses when scoring edges
BUFFER_FT = 150.0
# Q_score = 1 - exp(-d / 200 m), so an edge is within 200 m of a park or restroom when Q_score <= 1 - 1/e
QOL_THRESHOLD = 1.0 - np.exp(-1.0)
DEFAULT_WEIGHTS = {"w_c": 0.40, "w_t": 0.35, "w_q": 0.25}


def route_length_m(edges_gdf):
    if edges_gdf.empty:
        return 0.0
    return float(edges_gdf["length"].sum())


def count_nearby_points(edges_gdf, points_gdf, radius_ft=BUFFER_FT):
    # number of incidents within radius_ft of any street on the route
    if edges_gdf.empty or points_gdf.empty:
        return 0
    _, point_idx = points_gdf.sindex.query(
        edges_gdf.geometry, predicate="dwithin", distance=radius_ft
    )
    # an incident near two route edges is still one incident
    return len(np.unique(point_idx))


def per_km(count, length_m):
    if length_m <= 0:
        return 0.0
    return count / (length_m / 1000.0)


def qol_coverage_pct(edges_gdf):
    # percent of route length within 200 m of a park or public restroom
    total = route_length_m(edges_gdf)
    if total <= 0:
        return 0.0
    near = edges_gdf.loc[edges_gdf["Q_score"] <= QOL_THRESHOLD, "length"].sum()
    return 100.0 * float(near) / total


def composite_score(edges_gdf, w_c=0.40, w_t=0.35, w_q=0.25):
    # 100 means every street on the route has zero penalty, 0 means every street has the max penalty
    total = route_length_m(edges_gdf)
    if total <= 0:
        return 0.0
    penalty = w_c * edges_gdf["C_score"] + w_t * edges_gdf["T_score"] + w_q * edges_gdf["Q_score"]
    average_penalty = float((penalty * edges_gdf["length"]).sum()) / total
    return 100.0 * (1.0 - average_penalty)


def detour_pct(length_m, shortest_m):
    # extra distance compared with the shortest path between the same waypoints
    if shortest_m <= 0:
        return 0.0
    return 100.0 * (length_m / shortest_m - 1.0)


def evaluate_route(edges_gdf, crime_points, crash_points, shortest_m, weights=None):
    """Return every metric for one route as a dict."""
    if weights is None:
        weights = DEFAULT_WEIGHTS
    length_m = route_length_m(edges_gdf)
    crimes = count_nearby_points(edges_gdf, crime_points)
    crashes = count_nearby_points(edges_gdf, crash_points)
    return {
        "length_km": length_m / 1000.0,
        "crimes": crimes,
        "crashes": crashes,
        "crime_per_km": per_km(crimes, length_m),
        "crash_per_km": per_km(crashes, length_m),
        "qol_pct": qol_coverage_pct(edges_gdf),
        "composite": composite_score(edges_gdf, **weights),
        "detour_pct": detour_pct(length_m, shortest_m),
    }
