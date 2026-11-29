import geopandas as gpd
import pytest
from shapely.geometry import LineString, Point

from src.evaluation import metrics


def make_route():
    # two 1000 m edges in a row (geometry is in feet, the length column is in meters like OSMnx)
    return gpd.GeoDataFrame(
        {
            "length": [1000.0, 1000.0],
            "C_score": [0.0, 1.0],
            "T_score": [0.0, 0.5],
            "Q_score": [0.1, 0.9],
        },
        geometry=[LineString([(0, 0), (1000, 0)]), LineString([(1000, 0), (2000, 0)])],
        crs="EPSG:2263",
    )


def make_points(coords):
    return gpd.GeoDataFrame(geometry=[Point(x, y) for x, y in coords], crs="EPSG:2263")


def test_count_nearby_points_counts_each_point_once():
    # (1000, 10) touches both edges, (500, 400) is too far away
    points = make_points([(1000, 10), (200, 100), (500, 400)])
    assert metrics.count_nearby_points(make_route(), points) == 2


def test_per_km():
    assert metrics.per_km(10, 1000.0) == pytest.approx(10.0)
    assert metrics.per_km(5, 0) == 0.0


def test_qol_coverage_pct_uses_length_near_amenities():
    assert metrics.qol_coverage_pct(make_route()) == pytest.approx(50.0)


def test_composite_score():
    # edge 1 penalty 0.025, edge 2 penalty 0.4 + 0.175 + 0.225 = 0.8, equal lengths
    expected = 100.0 * (1.0 - (0.025 + 0.8) / 2)
    assert metrics.composite_score(make_route()) == pytest.approx(expected)


def test_detour_pct():
    assert metrics.detour_pct(1100.0, 1000.0) == pytest.approx(10.0)
    assert metrics.detour_pct(1000.0, 0.0) == 0.0


def test_evaluate_route_on_empty_route():
    empty = make_route().iloc[0:0]
    result = metrics.evaluate_route(empty, make_points([(0, 0)]), make_points([]), 1000.0)
    assert result["crimes"] == 0
    assert result["length_km"] == 0.0
