import pandas as pd
import pytest

from src.scoring import ingest


def test_crime_weight():
    assert ingest.crime_weight("ROBBERY") == 3
    assert ingest.crime_weight("ASSAULT 3 & RELATED OFFENSES") == 2
    assert ingest.crime_weight("GRAND LARCENY") == 1
    assert ingest.crime_weight("FORGERY") == 0


def test_clean_crime_drops_indoor_irrelevant_and_bad_coords():
    df = pd.DataFrame({
        "cmplnt_fr_dt": ["2024-05-01"] * 5,
        "ofns_desc": ["ROBBERY", "ROBBERY", "FORGERY", "ROBBERY", "ROBBERY"],
        "loc_of_occur_desc": [None, "INSIDE", None, None, None],
        "latitude": [40.75, 40.75, 40.75, None, 0.0],
        "longitude": [-73.98, -73.98, -73.98, None, 0.0],
    })
    out = ingest.clean_crime(df)
    assert len(out) == 1
    assert out.crs.to_epsg() == 2263
    assert out.iloc[0].weight == 3
    assert 900_000 < out.geometry.x.iloc[0] < 1_100_000


def test_clean_crashes_weight():
    df = pd.DataFrame({
        "crash_date": ["2024-05-01"], "latitude": [40.75], "longitude": [-73.98],
        "number_of_pedestrians_injured": [2], "number_of_pedestrians_killed": [1],
    })
    assert ingest.clean_crashes(df).iloc[0].weight == 7


def test_clean_parks_drops_retired():
    wkt = "MULTIPOLYGON (((-73.98 40.75, -73.979 40.75, -73.979 40.751, -73.98 40.75)))"
    df = pd.DataFrame({
        "signname": ["Kept", "Gone"], "retired": [False, True], "multipolygon": [wkt, wkt],
    })
    out = ingest.clean_parks(df)
    assert list(out.name) == ["Kept"]
    assert out.crs.to_epsg() == 2263


def test_clean_restrooms_applies_bbox():
    df = pd.DataFrame({
        "facility_name": ["In", "Out"], "latitude": [40.75, 40.60], "longitude": [-73.98, -73.98],
    })
    assert list(ingest.clean_restrooms(df).name) == ["In"]


def test_fetch_raises_when_short(monkeypatch):
    monkeypatch.setattr(ingest, "_count", lambda *a: 10)
    monkeypatch.setattr(ingest, "_page", lambda *a: pd.DataFrame())
    with pytest.raises(RuntimeError):
        ingest.fetch("x", "a", "1=1")


def test_fetch_uses_one_unsorted_request(monkeypatch):
    calls = []

    def fake_get(dataset_id, params):
        if params["$select"] == "count(*)":
            return pd.DataFrame({"count": [2]})
        calls.append(params)
        return pd.DataFrame({"a": [1, 2]})

    monkeypatch.setattr(ingest, "_get", fake_get)
    assert len(ingest.fetch("x", "a", "1=1")) == 2
    assert len(calls) == 1
    assert "$order" not in calls[0] and calls[0]["$limit"] >= 2


def test_get_retries_a_503_then_succeeds(monkeypatch):
    class Response:
        def __init__(self, status):
            self.status_code, self.text = status, "a\n1\n"

        def raise_for_status(self):
            if self.status_code >= 400:
                raise ingest.requests.HTTPError(response=self)

    replies = iter([Response(503), Response(200)])
    monkeypatch.setattr(ingest.requests, "get", lambda *a, **k: next(replies))
    monkeypatch.setattr(ingest.time, "sleep", lambda s: None)
    assert ingest._get("x", {}).a.tolist() == [1]
