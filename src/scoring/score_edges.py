"""Attach crime, traffic and quality-of-life penalties to every walk edge."""
from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
EDGES_PATH = PROJECT_ROOT / "data" / "graph" / "osmnx" / "manhattan_edges_2263.parquet"
CLEAN_DIR = PROJECT_ROOT / "data" / "clean"
OUTPUT_PATH = PROJECT_ROOT / "data" / "graph" / "processed" / "scored_edges_2263.parquet"

BUFFER_FT = 150.0
AMENITY_SCALE_FT = 656.168  # 200 m


def incident_density(
    edges: gpd.GeoDataFrame, points: gpd.GeoDataFrame, radius: float = BUFFER_FT
) -> np.ndarray:
    """Summed point weight within `radius` of each edge, per square foot of buffer."""
    point_idx, edge_idx = edges.sindex.query(points.geometry, predicate="dwithin", distance=radius)
    totals = np.bincount(
        edge_idx, weights=points["weight"].to_numpy(dtype="float64")[point_idx], minlength=len(edges)
    )
    # Dividing by area (not length) keeps very short edges from blowing up.
    return totals / edges.geometry.buffer(radius).area.to_numpy()


def normalize_p95(values: np.ndarray) -> np.ndarray:
    """Scale to [0, 1] by the 95th percentile of the nonzero values."""
    values = np.asarray(values, dtype="float64")
    nonzero = values[values > 0]
    if nonzero.size == 0:
        return np.zeros_like(values)
    return np.clip(values / np.percentile(nonzero, 95), 0.0, 1.0)


def amenity_penalty(
    edges: gpd.GeoDataFrame, amenities: gpd.GeoSeries, scale: float = AMENITY_SCALE_FT
) -> np.ndarray:
    """0 next to a park or restroom, rising toward 1 with distance from the edge midpoint."""
    midpoints = edges.geometry.interpolate(0.5, normalized=True)
    (point_idx, _), distances = amenities.sindex.nearest(
        midpoints, return_all=False, return_distance=True
    )
    nearest = np.empty(len(edges))
    nearest[point_idx] = distances
    return 1.0 - np.exp(-nearest / scale)


def near_network(
    points: gpd.GeoDataFrame, streets: gpd.GeoDataFrame, radius: float = BUFFER_FT
) -> np.ndarray:
    """Mask of points within `radius` of any street."""
    point_idx, _ = streets.sindex.query(points.geometry, predicate="dwithin", distance=radius)
    mask = np.zeros(len(points), dtype=bool)
    mask[point_idx] = True
    return mask


def score_edges(
    edges: gpd.GeoDataFrame,
    crime: gpd.GeoDataFrame,
    crashes: gpd.GeoDataFrame,
    parks: gpd.GeoDataFrame,
    restrooms: gpd.GeoDataFrame,
) -> gpd.GeoDataFrame:
    """Return a copy of `edges` with C_score, T_score and Q_score columns."""
    # Restrooms are downloaded by bbox; drop those in other boroughs, e.g. across a river.
    restrooms = restrooms[near_network(restrooms, edges)]
    amenities = gpd.GeoSeries(
        pd.concat([parks.geometry, restrooms.geometry], ignore_index=True), crs=edges.crs
    )
    scored = edges.copy()
    scored["C_score"] = normalize_p95(incident_density(edges, crime))
    scored["T_score"] = normalize_p95(incident_density(edges, crashes))
    scored["Q_score"] = amenity_penalty(edges, amenities)
    return scored


def _load(path: Path) -> gpd.GeoDataFrame:
    if not path.exists():
        raise FileNotFoundError(
            f"Missing {path}. Run src/graph/build_graph.py and src/scoring/ingest.py first."
        )
    return gpd.read_parquet(path)


def main() -> None:
    edges = _load(EDGES_PATH)
    layers = [
        _load(CLEAN_DIR / f"{name}.parquet").to_crs(edges.crs)
        for name in ("crime_points", "crash_points", "parks", "restrooms")
    ]
    scored = score_edges(edges, *layers)
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    scored.to_parquet(OUTPUT_PATH)
    print(scored[["C_score", "T_score", "Q_score"]].describe().round(3))
    print(f"Saved {len(scored):,} scored edges ({OUTPUT_PATH.stat().st_size / 1e6:.1f} MB).")


if __name__ == "__main__":
    main()
