import geopandas as gpd
import numpy as np
import polyline
from shapely.geometry import LineString, Point

from src.scoring.eda import in_coverage, near_network, top_decile_overlap


def test_top_decile_overlap():
    a = np.arange(100.0)
    assert top_decile_overlap(a, a) == 1.0
    assert top_decile_overlap(a, a[::-1]) == 0.0


def test_in_coverage_rejects_points_far_from_the_graph():
    nodes = gpd.GeoSeries(
        [Point(-73.98, 40.75), Point(-73.97, 40.76)], crs="EPSG:4326"
    ).to_crs("EPSG:2263")
    nodes = gpd.GeoDataFrame(geometry=nodes)
    inside = polyline.encode([(40.75, -73.98), (40.76, -73.97)])
    leaves = polyline.encode([(40.75, -73.98), (41.88, -87.63)])
    assert in_coverage(inside, nodes)
    assert not in_coverage(leaves, nodes)


def test_near_network_keeps_only_points_within_radius():
    streets = gpd.GeoDataFrame(geometry=[LineString([(0, 0), (100, 0)])], crs="EPSG:2263")
    points = gpd.GeoDataFrame(geometry=[Point(50, 150), Point(50, 151)], crs="EPSG:2263")
    assert near_network(points, streets).tolist() == [True, False]
