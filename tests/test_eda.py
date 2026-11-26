import geopandas as gpd
import numpy as np
import polyline
from shapely.geometry import Point

from src.scoring.eda import in_coverage, top_decile_overlap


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
