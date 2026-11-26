# Data Ingestion, Edge Scoring & EDA (Noah) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give the router real `C_score`, `T_score`, `Q_score` on every Manhattan walk edge, give Luis clean point layers for metrics, and produce Slides 2 and 3.

**Architecture:** `ingest.py` downloads and cleans four NYC Open Data sets into EPSG:2263 parquet files. `score_edges.py` joins them to Carson's edge table and writes the file `DijkstraRouter` already looks for. `eda.py` and `validate.py` read those outputs.

**Tech Stack:** Python 3.12+, pandas, GeoPandas (>=1.0), Shapely 2, requests, matplotlib, pytest.

**Spec:** `PLAN.md` (section 1, and "Noah" in sections 2 and 3)

## Schedule

Today is Nov 26. The Nov 18–24 items (cleaned data, scored graph, EDA) are not in the repo yet, and Luis's benchmarking depends on them.

| Date | Tasks | Handoff |
| :--- | :--- | :--- |
| Nov 26 | 1, 2 | Luis gets clean point layers |
| Nov 27 | 3 | Carson and Luis get `scored_edges_2263.parquet` |
| Nov 28 | 4, 5 | Charts and edge-case notes |
| Nov 29 | 6 | Slides 2 and 3 |
| Nov 30 | Rehearse and submit (slides due Dec 1) | |

## Global Constraints

- All geometry is in `EPSG:2263` (US survey feet).
- Crime and crash buffer: `150` ft. Park/restroom proximity reference: 200 m = `656.168` ft.
- Date window: `2024-01-01` through `2025-12-31`.
- Scores are penalties in `[0, 1]`: higher is worse. Parks and restrooms nearby means a **low** `Q_score`.
- Output path is exactly `data/graph/processed/scored_edges_2263.parquet`, with columns `C_score`, `T_score`, `Q_score` (float64, no NaN).
- The output keeps the `(u, v, key)` index, `length`, `geometry` and every other column of the input, with the same row count.
- `data/*` is gitignored. Never commit raw or processed data without Carson agreeing.
- Do not edit `src/graph/` or `src/routing/`; those are Carson's. Report problems instead.

## Choices PLAN.md leaves open

These are my proposals. Change them before Task 2 if you disagree, and state them on Slide 2.

| Choice | Proposal | Reason (from live queries on Nov 26) |
| :--- | :--- | :--- |
| Indoor crime | Drop `loc_of_occur_desc == "INSIDE"` | About 155k of 272k Manhattan complaints are indoors and don't affect someone on the street |
| Crime types and severity | 3: murder, rape, felony assault, robbery, kidnapping. 2: assault 3, sex crimes, dangerous weapons. 1: grand larceny, petit larceny, harassment 2. Everything else dropped | Forgery, fraud and similar offenses are not walking hazards |
| Crash severity | `pedestrians_injured + 5 * pedestrians_killed` | Fatalities should count for more |
| Area filter | Bounding box, not borough name | Many pedestrian crashes have no borough, and Marble Hill is policed by a Bronx precinct |
| C and T normalization | Severity sum / buffer area, divided by the 95th percentile of nonzero edges, capped at 1 | Counts are heavy-tailed; a plain max would push almost every edge to about 0 |
| Q | `1 - exp(-d / 656.168)`, `d` = edge midpoint to nearest park or operational restroom | Smooth decay on the same 200 m scale as Luis's metric |

## Review Focus

1. Source rows with blank or `0,0` coordinates: dropped, never plotted at null island (Task 2).
2. A download that stops early: row count must equal the API's `count(*)`, otherwise fail loudly (Task 2).
3. Edges with no incidents nearby: score `0.0`, never NaN (Task 3).
4. A layer with no incidents at all: normalization returns zeros without dividing by zero (Task 3).
5. Very short or zero-length edges: finite scores, because density divides by buffer area and not length (Task 3).

## File Structure

| File | Responsibility |
| :--- | :--- |
| `src/scoring/ingest.py` | Download and clean the four datasets |
| `src/scoring/score_edges.py` | Spatial joins, normalization, scored parquet |
| `src/scoring/eda.py` | Charts, overlap stats, dataset summary |
| `src/scoring/validate.py` | Edge-case checks on the scored graph |
| `tests/test_ingest.py`, `tests/test_score_edges.py`, `tests/test_eda.py` | Unit tests on small synthetic data, no network |
| `reports/` | Committed figures, stats and notes |

---

### Task 1: Environment and baseline graph

**Files:**
- Modify: `requirements.txt` (add `pandas`, `requests`, `matplotlib`, `pytest`)

**Interfaces:**
- Produces: `data/graph/osmnx/manhattan_edges_2263.parquet` and `manhattan_nodes_2263.parquet`

- [ ] **Step 1: Branch**: `git checkout -b noah/data-scoring-eda`
- [ ] **Step 2: Add the four packages to `requirements.txt`**
- [ ] **Step 3: Create the venv and install**

```powershell
python -m venv venv; .\venv\Scripts\Activate.ps1; pip install -r requirements.txt
```

- [ ] **Step 4: Build the graph**: `python src/graph/build_graph.py`. Expected: `Saved N nodes and M edges.` OSM rate limits can make this fail; rerun later.
- [ ] **Step 5: Confirm the router runs on mock scores**: `python src/routing/routing.py`. Expected: `Using unscored edges backup parquet file`, six model lines, `Saved test_routes.geojson`.
- [ ] **Step 6: Commit** `requirements.txt` as `chore: add data pipeline dependencies`

---

### Task 2: Ingest and clean NYC Open Data

**Files:**
- Create: `src/scoring/ingest.py`
- Test: `tests/test_ingest.py`

**Interfaces:**
- Produces, all in `data/clean/`, GeoParquet, EPSG:2263:
  - `crime_points.parquet`: `date`, `offense`, `weight`, `geometry`
  - `crash_points.parquet`: `date`, `injured`, `killed`, `weight`, `geometry`
  - `parks.parquet`: `name`, `geometry` (polygons)
  - `restrooms.parquet`: `name`, `geometry`
- Functions: `fetch(dataset_id: str, select: str, where: str, page: int = 50000) -> pd.DataFrame`, `crime_weight(offense: str) -> int`, `clean_crime(df)`, `clean_crashes(df)`, `clean_parks(df)`, `clean_restrooms(df)`, each `(pd.DataFrame) -> gpd.GeoDataFrame`

**Sources** (`https://data.cityofnewyork.us/resource/<id>.csv`):

| Layer | ID | Server-side filter |
| :--- | :--- | :--- |
| NYPD complaints, historic | `qgea-i56i` | `cmplnt_fr_dt` in window, bbox |
| Motor vehicle crashes | `h9gi-nx95` | `crash_date` in window, bbox, pedestrians injured or killed > 0 |
| Parks Properties | `enfh-gkve` | `borough='M'` |
| Public Restrooms | `i7jb-7jku` | `status='Operational'` |

Bbox: latitude `40.675` to `40.885`, longitude `-74.05` to `-73.90`. NYC's crash table is the source behind Vision Zero collision data.

- [ ] **Step 1: Write the failing tests**

```python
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

def test_fetch_raises_when_short(monkeypatch):
    monkeypatch.setattr(ingest, "_count", lambda *a: 10)
    monkeypatch.setattr(ingest, "_page", lambda *a: pd.DataFrame())
    with pytest.raises(RuntimeError):
        ingest.fetch("x", "a", "1=1")
```

- [ ] **Step 2: Run** `python -m pytest tests/test_ingest.py -v`. Expected: FAIL (module missing)
- [ ] **Step 3: Implement `src/scoring/ingest.py`**
  - `_count(dataset_id, where) -> int` and `_page(dataset_id, select, where, limit, offset) -> pd.DataFrame` wrap `requests.get`; `_page` orders by `:id`.
  - `fetch` pages until an empty page, then raises `RuntimeError` if the total differs from `_count`.
  - `clean_parks` reads the `multipolygon` WKT column, drops `retired` rows, takes the name from `signname`.
  - `clean_restrooms` takes the name from `facility_name` and applies the bbox.
  - Running the file writes the four parquet files and prints raw and kept row counts to `reports/ingest_counts.csv`.
- [ ] **Step 4: Run the tests.** Expected: PASS
- [ ] **Step 5: Run** `python src/scoring/ingest.py`. Expected: four files; crash rows in the thousands; no layer empty.
- [ ] **Step 6: Commit** code, tests and `reports/ingest_counts.csv` as `feat: ingest and clean NYC open data layers`
- [ ] **Step 7: Send Luis** the schema above and the four files

---

### Task 3: Score edges

**Files:**
- Create: `src/scoring/score_edges.py`
- Test: `tests/test_score_edges.py`
- Modify: `README.md` (add ingest and scoring steps between steps 4 and 5)

**Interfaces:**
- Consumes: the Task 2 files and `data/graph/osmnx/manhattan_edges_2263.parquet`
- Produces: `data/graph/processed/scored_edges_2263.parquet`
- Functions:
  - `incident_density(edges: gpd.GeoDataFrame, points: gpd.GeoDataFrame, radius: float = 150.0) -> np.ndarray`
  - `normalize_p95(values: np.ndarray) -> np.ndarray`
  - `amenity_penalty(edges, amenities: gpd.GeoSeries, scale: float = 656.168) -> np.ndarray`
  - `score_edges(edges, crime, crashes, parks, restrooms) -> gpd.GeoDataFrame`

- [ ] **Step 1: Write the failing tests**

```python
import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import LineString, Point
from src.scoring import score_edges as se

CRS = "EPSG:2263"

def edges(*lines):
    idx = pd.MultiIndex.from_tuples([(i, i + 1, 0) for i in range(len(lines))], names=["u", "v", "key"])
    return gpd.GeoDataFrame({"length": [l.length for l in lines]}, geometry=list(lines), index=idx, crs=CRS)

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
```

- [ ] **Step 2: Run** `python -m pytest tests/test_score_edges.py -v`. Expected: FAIL (module missing)
- [ ] **Step 3: Implement `src/scoring/score_edges.py`**
  - `incident_density`: `edges.sindex.query(points.geometry, predicate="dwithin", distance=radius)`, then `np.bincount` of weights, divided by each edge's buffer area. Do not buffer-and-join row by row.
  - `normalize_p95`: percentile over nonzero values only.
  - `amenity_penalty`: midpoint by `interpolate(0.5, normalized=True)`, then `sindex.nearest`.
  - Fail with a clear message if any input file is missing.
- [ ] **Step 4: Run the tests.** Expected: PASS
- [ ] **Step 5: Run** `python src/scoring/score_edges.py`, then `python src/routing/routing.py`. Expected: `Using scored edges parquet file` and `Ours_RightOfWay` differs from `B2_Shortest` in length for at least one sample polyline.
- [ ] **Step 6: Update the README and commit** as `feat: score walk edges for crime, crash and quality of life`
- [ ] **Step 7: Open a PR and send Carson and Luis the parquet file**

---

### Task 4: EDA and dataset summary

**Files:**
- Create: `src/scoring/eda.py`
- Test: `tests/test_eda.py`

**Interfaces:**
- Consumes: Task 2 files, the scored parquet, `snap_strava_to_graph(G_proj, encoded_str)["original_snapped_nodes"]`
- Produces: `reports/figures/*.png` (300 dpi), `reports/eda_stats.json`
- Functions: `top_decile_overlap(a: np.ndarray, b: np.ndarray) -> float` (Jaccard of the top 10% of edges by each score)

- [ ] **Step 1: Write the failing test**

```python
import numpy as np
from src.scoring.eda import top_decile_overlap

def test_top_decile_overlap():
    a = np.arange(100.0)
    assert top_decile_overlap(a, a) == 1.0
    assert top_decile_overlap(a, a[::-1]) == 0.0
```

- [ ] **Step 2: Run** `python -m pytest tests/test_eda.py -v`. Expected: FAIL
- [ ] **Step 3: Implement.** Deduplicate the two directions of each street before any statistic. Produce:
  1. Map of high-crime vs high-crash vs both (top decile). This is the "why all three layers" argument.
  2. Correlation matrix of C, T, Q.
  3. Score distributions (three histograms).
  4. Strava routes: share of route length on top-decile crash edges, compared with the share across all of Manhattan. Take polylines from Luis's corpus (one per line in a text file passed as an argument); until it exists, use the three in `routing.py`.
  5. `eda_stats.json`: row counts per dataset, offense mix, injured and killed totals, edge count, overlap values.
- [ ] **Step 4: Run tests, then** `python src/scoring/eda.py`. Expected: PASS, then the figures and JSON. Open each PNG and check labels and legends.
- [ ] **Step 5: Read the numbers before writing claims.** If crime and crash hotspots overlap heavily, or Strava routes do not favor high-injury streets, report that. PLAN.md's examples are hypotheses.
- [ ] **Step 6: Commit** code, tests and `reports/` as `feat: add EDA charts and dataset summary`

---

### Task 5: Edge-case validation (bridges, Central Park)

**Files:**
- Create: `src/scoring/validate.py`, `reports/validation.md`

**Interfaces:**
- Consumes: the scored parquet, `DijkstraRouter().route_from_polyline(encoded, lam=1.5)`

- [ ] **Step 1: Implement checks** that print pass/fail:
  - Row count and index match the unscored edges; no NaN; all scores in `[0, 1]`
  - Share of edges with `C_score == 0` and with `T_score == 0`
  - Mean scores for edges inside Central Park, on `bridge`-tagged edges, and on Roosevelt, Randalls and Governors Islands. Park interiors should have `Q_score` near 0.
  - Route a polyline for each of: a Central Park loop, a bridge approach, a Marble Hill walk, a point outside Manhattan
  - Route all sample polylines at `lam` 0, 1.5 and 5; at `lam=0` the Right-of-Way length equals the shortest length
- [ ] **Step 2: Run** `python src/scoring/validate.py` and record results in `reports/validation.md`
- [ ] **Step 3: Check these two likely issues in Carson's code and report them to Carson** (read from the source, not yet reproduced):
  - `ox.nearest_nodes` always returns a node, so a polyline outside Manhattan probably snaps to the edge of the graph instead of raising the "outside the loaded graph coverage" error.
  - `map_match.py` skips a segment with no path, which leaves a gap that `extract_route_edges` would then reject with `NetworkXNoPath`.
- [ ] **Step 4: Commit** as `test: validate scored graph edge cases`

---

### Task 6: Slides 2 and 3

- [ ] **Slide 2, Data Sources and Preprocessing:** the four datasets with row counts from `ingest_counts.csv`, the pipeline (download, filter, project to 2263, 150 ft buffer, normalize), and the choices table above
- [ ] **Slide 3, Data Analysis and Insights:** the hotspot overlap map, one Strava exposure number, and one sentence on why all three layers matter, using the measured values
- [ ] **Name the limits:** reported complaints are not all crime; 2024–2025 only; no pedestrian-volume normalization, so busy streets look riskier; OSM and NYPD location precision
- [ ] **Send both slides to Luis** for deck assembly, and keep each to about one minute of speaking

---

## Raise with the team now

- **Data sharing:** `data/*` is gitignored, so Luis needs your files directly, and Carson's Streamlit Community Cloud deploy has no scored graph unless one is committed or downloaded at startup. Check the file size after Task 3 and agree on a method.
- **GraphML:** PLAN.md mentions `GraphML`/`Parquet`. The router reads only parquet, so this plan skips a scored GraphML. Confirm Luis doesn't need one.
- **Luis's metrics:** Crime/km and Crash/km should use your `data/clean` points, so the filtering matches the router's.
