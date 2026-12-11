# Right-of-Way

Right-of-Way compares walking routes using street-level crime, pedestrian crash, and quality-of-life data. The repository includes the graph and cleaned parquet files used for the current app and evaluation. You can run both without downloading the source datasets.

## Getting Started

### 1. Create a Virtual Environment
**Note:** Use Python 3.12+.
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

## Run the App

The committed parquet files are ready to use. Start the app with:
```bash
streamlit run app.py
```

The app uses `data/graph/osmnx/manhattan_nodes_2263.parquet` and `data/graph/processed/scored_edges_2263.parquet` for routing. Crime and crash rates use `data/clean/crime_points.parquet` and `data/clean/crash_points.parquet`. 

### Use Your Own Strava Routes or Try These

* **Origin:** Broadway & W 181st St
* **Destination:** Fort Washington Ave & W 168th
* **Polyline:**
    ```text
    cqixF`qgbMHYb@PbBrBlB|BTP?DXVV`@d@f@BAVRAJB?Kj@OfAa@vDCj@~C~@fBf@?BTH@CzM~DfA^x@`@RN?AdBpAABPRBEz@j@h@RVHdBf@
    ```

---

* **Origin:** Convent Ave & W 138th St
* **Destination:** Broadway & W 125th St
* **Polyline:**
    ```text
    cvcxFxfjbMHUOb@~IbGXVCDPZ@E`A~B`@h@hCfBy@jCMp@rA|@Y~@`@~@f@b@p@~@KZMpAKh@M^pBtAm@hBk@jBzA~@^PAFnAv@XV
    ```

---

* **Origin:** 1st Ave & E 116th St
* **Destination:** 2nd Ave & E 96th St
* **Polyline:**
    ```text
    m}~wFxogbMyCjJc@nASv@rAz@VJAB\Tj@^RPxCnB?BTL@Ax@h@`@X^R?AhBnAzBxA?BRN@AdBhAp@h@pAx@VJRRpCfBXHd@ZCDh@Z`BhA?@nAv@l@d@ZX@ExE`D^X@ErA|@VLl@d@t@d@b@RDJ~AdA@BXP@EhExCHDAB`@R@Ad@Z^Nb@X
    ```

## Run the Evaluation

The route corpus is committed in `data/corpus/routes.csv` and `data/corpus/polylines.txt`. The benchmark uses the committed graph and scored edges, and skips routes whose points fall outside street-network coverage. 

### 1. Run the Benchmark and Lambda Sweep
```bash
python src/evaluation/benchmark.py
```
**OR** a quick run on the first 10 routes:
```bash
python src/evaluation/benchmark.py 10
```
**Outputs:**
- `reports/benchmark/results.md`: main comparison, ablation, and lambda tables.
- `reports/benchmark/summary.csv`, `route_metrics.csv`, `lambda_sweep.csv`, `lambda_sweep_routes.csv`: summary and per-route results.
- `reports/figures/benchmark_comparison.png` and `reports/figures/lambda_sensitivity.png`.

The main comparison and ablation use lambda = 1.5 (the app default). The lambda sweep tests 0, 0.5, 1, 1.5, 2, 3, and 5 for Right-of-Way.

### 2. Run EDA with the Route Corpus
```bash
python src/scoring/eda.py data/corpus/polylines.txt
```
**Outputs:** `reports/eda_stats.json` and the EDA figures in `reports/figures/`, including `strava_crash_exposure.png`.

### 3. Run Tests
```bash
python -m pytest
```

## Recreate the Data (Optional)

Parquet files used by the app and evaluation are committed, recreate them if you want to refresh source data or graph (internet access required). 

### 1. Build Manhattan Walking Nodes and Edges
**Note:** OpenStreetMap queries can be slow or rate-limited.
```bash
python src/graph/build_graph.py
```
**Outputs** in `data/graph/osmnx/`: `manhattan_nodes_2263.parquet` and `manhattan_edges_2263.parquet` (EPSG:2263).

### 2. Download and Clean NYC Open Data
**Note:** The crime download can take 5–10 minutes.
```bash
python src/scoring/ingest.py
```
**Outputs** in `data/clean/` (EPSG:2263): `crime_points.parquet`, `crash_points.parquet`, `parks.parquet`, and `restrooms.parquet`. The incident date range and geographic filters are defined in `src/scoring/ingest.py`.

### 3. Score Street Edges
```bash
python src/scoring/score_edges.py
```
**Output:** `data/graph/processed/scored_edges_2263.parquet`, with `C_score`, `T_score`, and `Q_score` penalties in [0, 1] (higher is worse).

### 4. Regenerate the Test Route Corpus (Optional)

The committed corpus was fetched using the Google Routes API. You do not need an API key unless you change `src/corpus/route_pairs.csv` and want to fetch those routes again. Google Cloud billing and Routes API access are required; keep the key private.

**macOS / Linux:**
```bash
export GOOGLE_MAPS_API_KEY="your-key"
python src/corpus/fetch_routes.py
```
**Windows (PowerShell):**
```powershell
$env:GOOGLE_MAPS_API_KEY = "your-key"
python src/corpus/fetch_routes.py
```
The corpus contains 185 Manhattan walking routes (3 are skipped for having points out of the map): 140 one-way routes and 45 loops. The fetch script skips routes already saved.

## Metric Definitions

| Metric | Definition |
| :--- | :--- |
| Crime/km | Crime complaints within 150 ft of any street on the route, counted once each, divided by route length in km. |
| Crashes/km | Pedestrian crash records within 150 ft of the route, counted once each, divided by route length in km. |
| QoL coverage % | Share of route length on edges within 200 m of a park or restroom (`Q_score <= 1 - 1/e`). |
| Composite score | `100 * (1 - length-weighted average of 0.40 C + 0.35 T + 0.25 Q)`; 100 means no penalties. |
| Detour % | Extra length compared with the shortest path through the same waypoints. |

## Build the Final Report
The report uses the ACM sigconf template. Compile `paper/main.tex` with pdflatex + bibtex (or upload the `paper/` folder to Overleaf). Each section is in `paper/sections/`.

Tables and figures, run from the repo root (needs the data from Recreate the Data):
```bash
python src/evaluation/benchmark.py                 # main results table, ablation and lambda sweep
python paper/make_figures.py                       # data figures 1 to 3 (density, hotspot map, route lengths)
python paper/make_case_study.py                    # case study figure
python paper/weight_sweep.py default,equal,crime_heavy,crash_heavy,comfort_heavy   # weight sensitivity table
python paper/buffer_sweep.py 75,150,300            # buffer size sensitivity table
```
