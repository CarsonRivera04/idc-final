# Right-of-Way
## Getting Started
### 1. Create a Virtual Environment
**Note:** Use Python 3.12+ 
```bash
python -m venv venv
```
**OR**
```bash
python3 -m venv venv
```
### 2. Activate the Virtual Environment
**macOS / Linux:**
```bash
source venv/bin/activate
```
**Windows (Command Prompt):**
```cmd
venv\Scripts\activate
```
**Windows (PowerShell):**
```powershell
.\venv\Scripts\Activate.ps1
```
### 3. Install Dependencies
```bash
pip install -r requirements.txt
```
### 4. Build Manhattan Walking Nodes and Edges 
**Note:** OpenStreetMap queries are often rate-limited and can take a while/fail. This is why we build the graph once, but this step can fail sometimes. 
```bash
python src/graph/build_graph.py
```
**Outputs:**
- data/graph/manhattan_edges_2263.parquet: Spatial table of all Manhattan street segments (lengths and geometries in feet) used by score_edges.py to join crime, crash, and park scores.
- data/graph/manhattan_nodes_2263.parquet: Spatial table of all Manhattan intersections paired with the scored edges file in router.py to rebuild the weighted routing graph. 
### 5. Download and Clean NYC Open Data
**Note:** The crime download is large and can take 5–10 minutes.
```bash
python src/scoring/ingest.py
```
**Outputs** (EPSG:2263) in `data/clean/`: `crime_points`, `crash_points`, `parks`, `restrooms` (`.parquet`).
### 6. Score Street Edges
```bash
python src/scoring/score_edges.py
```
**Outputs:**
- data/graph/processed/scored_edges_2263.parquet: Edges with `C_score`, `T_score`, `Q_score` penalties in [0, 1] (higher is worse). Without this file, routing uses random scores.
### 7. Build the Test Route Corpus (Google Routes API)
**Note:** Already done. `data/corpus/routes.csv` and `data/corpus/polylines.txt` are committed, so you do **not** need a Google key. Only rerun this if you change `src/corpus/route_pairs.csv`. Key setup is in `EVALUATION.md`.
```bash
export GOOGLE_MAPS_API_KEY="your-key"
python src/corpus/fetch_routes.py
```
**Windows (PowerShell):**
```powershell
$env:GOOGLE_MAPS_API_KEY = "your-key"
python src/corpus/fetch_routes.py
```
**Outputs:**
- `data/corpus/routes.csv`: 185 Manhattan walking routes (140 one-way, 45 loops) with their encoded polylines.
- `data/corpus/polylines.txt`: the same polylines, one per line, for `eda.py`.
### 8. Run the Benchmark and Lambda Sweep
**Note:** Needs steps 4 to 7 first. Takes about 2 minutes. Routes that leave the street graph (the 3 Roosevelt Island routes) are skipped automatically, so 182 routes are used.
```bash
python src/evaluation/benchmark.py
```
**OR** a quick test on the first 10 routes:
```bash
python src/evaluation/benchmark.py 10
```
**Outputs:**
- `reports/benchmark/results.md`: main comparison, ablation and lambda tables (Slides 6 and 7).
- `reports/benchmark/summary.csv`, `route_metrics.csv`, `lambda_sweep.csv`, `lambda_sweep_routes.csv`: summary and per-route numbers.
- `reports/figures/benchmark_comparison.png` and `reports/figures/lambda_sensitivity.png`
- Metric definitions are in `EVALUATION.md`.
### 9. Rerun EDA with the Route Corpus
```bash
python src/scoring/eda.py data/corpus/polylines.txt
```
**Outputs:** `reports/eda_stats.json` and the EDA figures in `reports/figures/` (including `strava_crash_exposure.png`).
### 10. Create routes of 5 baselines and our approach 
**Note:** Currently, polyline is hardcoded in the main function 
**Note:** Running this file on its own will be removed when streamlit app is complete 
```bash
python src/routing/routing.py
```
**Outputs:**
- `test_routes.geojson` which you can import into [geojson](https://geojson.io/). *Note:* this is temporary and will be removed later
### 11. Run Streamlit app locally 
```bash
streamlit run app.py 
```
### 12. Run Tests
```bash
python -m pytest
```
