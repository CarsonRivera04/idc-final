# Evaluation: Test Corpus, Metrics and Benchmark (Luis)

## 1. Build the test corpus (Google Routes API)
`src/corpus/route_pairs.csv` lists 185 Manhattan routes: 140 one-way walks (P001-P140) and 45 loops (L001-L045) that start and end at the same place. `fetch_routes.py` asks Google for the walking route of each one.

**One-time key setup**
1. In the Google Cloud console, create a project and attach a billing account (required, but 185 calls are far below the free monthly usage for Compute Routes).
2. Enable **Routes API** (not the legacy Directions API, which new projects can no longer enable).
3. Create an API key and restrict it to the Routes API. Never commit the key.

**Run it**
```powershell
$env:GOOGLE_MAPS_API_KEY = "your-key"
python src/corpus/fetch_routes.py
```
```bash
export GOOGLE_MAPS_API_KEY="your-key"
python src/corpus/fetch_routes.py
```
**Outputs** (committed so nobody else needs a key):
- `data/corpus/routes.csv`: one row per route with its encoded polyline and Google distance.
- `data/corpus/polylines.txt`: one polyline per line, for Noah's `python src/scoring/eda.py data/corpus/polylines.txt`.

If a route fails, run the script again. It skips routes that are already saved.

## 2. Run the benchmark
Needs the graph (`build_graph.py`), Noah's cleaned data (`src/scoring/ingest.py`) and scored edges (`src/scoring/score_edges.py`) first.
```bash
python src/evaluation/benchmark.py       # all routes
python src/evaluation/benchmark.py 10    # quick test on 10 routes
```
Routes with any point more than 500 ft from the street network are skipped (same rule as Noah's `in_coverage`).

**Outputs**
- `reports/benchmark/results.md`: main comparison, ablation and lambda tables, ready for slides 6 and 7.
- `reports/benchmark/summary.csv`, `route_metrics.csv`, `lambda_sweep.csv`, `lambda_sweep_routes.csv`
- `reports/figures/benchmark_comparison.png` and `reports/figures/lambda_sensitivity.png`

The main comparison and ablation use lambda = 1.5 (the app default). The sweep tries lambda = 0, 0.5, 1, 1.5, 2, 3 and 5 for Right-of-Way only.

## 3. Metric definitions (`src/evaluation/metrics.py`)
| Metric | Definition |
| :--- | :--- |
| Crime/km | Crime complaints within 150 ft of any street on the route, counted once each, divided by route km |
| Crashes/km | Pedestrian crash records within 150 ft of the route, counted once each, divided by route km |
| QoL coverage % | Share of route length on edges within 200 m of a park or restroom (`Q_score <= 1 - 1/e`) |
| Composite score | `100 * (1 - length-weighted average of 0.40 C + 0.35 T + 0.25 Q)`, so 100 is a penalty-free route |
| Detour % | Extra length compared with the shortest path through the same waypoints |

**Units:** OSMnx stores the edge `length` column in meters, while geometry (buffers, distances) is EPSG:2263 feet.

Run the tests with `python -m pytest tests/test_metrics.py`.

## 4. Limits to mention
- **B1 is a Google walking route, not a real Strava run.** Strava does not share other users' routes, so B1 stands for "what a navigation app tells you to walk".
- Crime and crash rates use raw counts, so very busy streets look riskier (no pedestrian volume adjustment, same as Noah's scores).
