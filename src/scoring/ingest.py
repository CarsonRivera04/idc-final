"""Download and clean the NYC Open Data layers into EPSG:2263 parquet files."""
from __future__ import annotations

import io
import time
from pathlib import Path

import geopandas as gpd
import pandas as pd
import requests
import shapely

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CLEAN_DIR = PROJECT_ROOT / "data" / "clean"
COUNTS_PATH = PROJECT_ROOT / "reports" / "ingest_counts.csv"

BASE_URL = "https://data.cityofnewyork.us/resource"
CRS = "EPSG:2263"
LAT_MIN, LAT_MAX = 40.675, 40.885
LON_MIN, LON_MAX = -74.05, -73.90
START, END = "2024-01-01T00:00:00", "2025-12-31T23:59:59"

CRIME_WEIGHTS = {
    "MURDER & NON-NEGL. MANSLAUGHTER": 3,
    "RAPE": 3,
    "FELONY ASSAULT": 3,
    "ROBBERY": 3,
    "KIDNAPPING & RELATED OFFENSES": 3,
    "ASSAULT 3 & RELATED OFFENSES": 2,
    "SEX CRIMES": 2,
    "DANGEROUS WEAPONS": 2,
    "GRAND LARCENY": 1,
    "PETIT LARCENY": 1,
    "HARRASSMENT 2": 1,  # NYPD's spelling
}


def crime_weight(offense: str) -> int:
    """Severity of an offense to someone on the street; 0 means ignore it."""
    return CRIME_WEIGHTS.get(offense, 0)


def _get(dataset_id: str, params: dict, attempts: int = 5) -> pd.DataFrame:
    """Request CSV rows, retrying the portal's temporary failures."""
    for attempt in range(1, attempts + 1):
        try:
            response = requests.get(f"{BASE_URL}/{dataset_id}.csv", params=params, timeout=600)
            response.raise_for_status()
            return pd.read_csv(io.StringIO(response.text), low_memory=False)
        except requests.RequestException as error:
            status = getattr(error.response, "status_code", None)
            permanent = status is not None and status < 500 and status != 429
            if permanent or attempt == attempts:
                raise
            print(f"  {dataset_id}: {status or type(error).__name__}, retrying ({attempt}/{attempts})")
            time.sleep(15 * attempt)


def _count(dataset_id: str, where: str) -> int:
    return int(_get(dataset_id, {"$select": "count(*)", "$where": where}).iloc[0, 0])


def _page(dataset_id: str, select: str, where: str, limit: int) -> pd.DataFrame:
    # No $order: sorting a filtered query on the server is slow enough to time out.
    return _get(dataset_id, {"$select": select, "$where": where, "$limit": limit})


def fetch(dataset_id: str, select: str, where: str, limit: int = 2_000_000) -> pd.DataFrame:
    """Download every matching row in one request, failing if it disagrees with count(*).

    One request, because paging without a sort order can repeat or skip rows.
    """
    expected = _count(dataset_id, where)
    print(f"  {dataset_id}: downloading {expected:,} rows (large layers take several minutes)")
    frame = _page(dataset_id, select, where, limit)
    if len(frame) != expected:
        raise RuntimeError(f"{dataset_id}: downloaded {len(frame)} rows, expected {expected}.")
    return frame


def _points(df: pd.DataFrame) -> gpd.GeoDataFrame:
    """Keep rows with coordinates inside the bbox and project them to EPSG:2263."""
    lat = pd.to_numeric(df["latitude"], errors="coerce")
    lon = pd.to_numeric(df["longitude"], errors="coerce")
    keep = lat.between(LAT_MIN, LAT_MAX) & lon.between(LON_MIN, LON_MAX)
    return gpd.GeoDataFrame(
        df[keep].copy(),
        geometry=gpd.points_from_xy(lon[keep], lat[keep]),
        crs="EPSG:4326",
    ).to_crs(CRS)


def clean_crime(df: pd.DataFrame) -> gpd.GeoDataFrame:
    weight = df["ofns_desc"].map(crime_weight)
    keep = (weight > 0) & (df["loc_of_occur_desc"] != "INSIDE")
    out = _points(df[keep].assign(weight=weight[keep]))
    out = out.rename(columns={"cmplnt_fr_dt": "date", "ofns_desc": "offense"})
    return out[["date", "offense", "weight", "geometry"]].reset_index(drop=True)


def clean_crashes(df: pd.DataFrame) -> gpd.GeoDataFrame:
    injured = pd.to_numeric(df["number_of_pedestrians_injured"], errors="coerce").fillna(0).astype(int)
    killed = pd.to_numeric(df["number_of_pedestrians_killed"], errors="coerce").fillna(0).astype(int)
    out = _points(df.assign(injured=injured, killed=killed, weight=injured + 5 * killed))
    out = out[out["weight"] > 0].rename(columns={"crash_date": "date"})
    return out[["date", "injured", "killed", "weight", "geometry"]].reset_index(drop=True)


def clean_parks(df: pd.DataFrame) -> gpd.GeoDataFrame:
    retired = df["retired"].astype(str).str.lower() == "true"
    df = df[~retired & df["multipolygon"].notna()]
    return gpd.GeoDataFrame(
        {"name": df["signname"].to_numpy()},
        geometry=shapely.from_wkt(df["multipolygon"].to_numpy()),
        crs="EPSG:4326",
    ).to_crs(CRS)


def clean_restrooms(df: pd.DataFrame) -> gpd.GeoDataFrame:
    out = _points(df).rename(columns={"facility_name": "name"})
    return out[["name", "geometry"]].reset_index(drop=True)


def _where_points(date_column: str, extra: str = "") -> str:
    where = (
        f"{date_column} between '{START}' and '{END}' "
        f"AND latitude between {LAT_MIN} and {LAT_MAX} "
        f"AND longitude between {LON_MIN} and {LON_MAX}"
    )
    return f"{where} AND {extra}" if extra else where


# layer name -> (dataset id, columns, server-side filter, cleaner)
LAYERS = {
    "crime_points": (
        "qgea-i56i",
        "cmplnt_fr_dt,ofns_desc,loc_of_occur_desc,latitude,longitude",
        _where_points("cmplnt_fr_dt"),
        clean_crime,
    ),
    "crash_points": (
        "h9gi-nx95",
        "crash_date,latitude,longitude,number_of_pedestrians_injured,number_of_pedestrians_killed",
        _where_points(
            "crash_date",
            "(number_of_pedestrians_injured > 0 OR number_of_pedestrians_killed > 0)",
        ),
        clean_crashes,
    ),
    "parks": ("enfh-gkve", "signname,retired,multipolygon", "borough='M'", clean_parks),
    "restrooms": (
        "i7jb-7jku",
        "facility_name,latitude,longitude",
        "status='Operational'",
        clean_restrooms,
    ),
}


def main() -> None:
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    COUNTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    counts = []
    for name, (dataset_id, select, where, clean) in LAYERS.items():
        raw = fetch(dataset_id, select, where)
        cleaned = clean(raw)
        if cleaned.empty:
            raise RuntimeError(f"Layer {name} is empty after cleaning.")
        cleaned.to_parquet(CLEAN_DIR / f"{name}.parquet")
        counts.append(
            {"layer": name, "dataset_id": dataset_id, "raw_rows": len(raw), "kept_rows": len(cleaned)}
        )
        print(f"{name}: kept {len(cleaned):,} of {len(raw):,} rows")
    pd.DataFrame(counts).to_csv(COUNTS_PATH, index=False)


if __name__ == "__main__":
    main()
