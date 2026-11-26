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
- data/graph/manhattan_walk_2263.graphml: Complete Manhattan walkable street network saved as a single projected graph (EPSG:2263) for snapping Strava polylines to intersections in map_match.py.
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
### 7. Create routes of 5 baselines and our approach 
**Note:** Currently, polyline is hardcoded in the main function 
```bash
python src/routing/routing.py
```
**Outputs:**
- `test_routes.geojson` which you can import into [geojson](https://geojson.io/). *Note:* this is temporary and will be removed later