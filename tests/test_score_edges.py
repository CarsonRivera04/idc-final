import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import LineString, Point

from src.scoring import score_edges as se

CRS = "EPSG:2263"


def edges(*lines):
    idx = pd.MultiIndex.from_tuples(
        [(i, i + 1, 0) for i in range(len(lines))], names=["u", "v", "key"]
    )
    return gpd.GeoDataFrame(
        {"length": [l.length for l in lines]}, geometry=list(lines), index=idx, crs=CRS
    )


def points(xy, w):
    return gpd.GeoDataFrame({"weight": w}, geometry=[Point(*p) for p in xy], crs=CRS)


def test_density_uses_150ft_buffer_and_weights():
    line = LineString([(0, 0), (100, 0)])
    out = se.incident_density(edges(line), points([(50, 150), (50, 151)], [3, 2]))
    assert out[0] == pytest.approx(3 / line.buffer(150).area)


def test_normalize():
    np.testing.assert_allclose(se.normalize_p95(np.array([0, 10, 10, 10, 10.0])), [0, 1, 1, 1, 1])
    np.testing.assert_allclose(se.normalize_p95(np.zeros(3)), [0, 0, 0])


def test_amenity_penalty():
    e = edges(LineString([(-10, 0), (10, 0)]), LineString([(646.168, 0), (666.168, 0)]))
    out = se.amenity_penalty(e, gpd.GeoSeries([Point(0, 0)], crs=CRS))
    np.testing.assert_allclose(out, [0, 1 - np.exp(-1)], atol=1e-6)


def test_score_edges_contract():
    e = edges(LineString([(0, 0), (100, 0)]), LineString([(5000, 0), (5000, 0)]))
    p = points([(50, 0)], [1])
    parks = gpd.GeoDataFrame(geometry=[Point(0, 0).buffer(10)], crs=CRS)
    out = se.score_edges(e, p, p, parks, points([(0, 0)], [1]))
    assert out.index.equals(e.index) and set(e.columns) <= set(out.columns)
    for col in ("C_score", "T_score", "Q_score"):
        assert out[col].dtype == "float64" and out[col].between(0, 1).all()
    assert out.C_score.iloc[1] == 0.0


def test_restrooms_off_the_network_do_not_count():
    e = edges(LineString([(0, 0), (100, 0)]))
    p = points([(50, 0)], [1])
    parks = gpd.GeoDataFrame(geometry=[Point(50, 5000)], crs=CRS)
    across_the_river = points([(50, 400)], [1])
    out = se.score_edges(e, p, p, parks, across_the_river)
    assert out.Q_score.iloc[0] == pytest.approx(1 - np.exp(-5000 / 656.168))
