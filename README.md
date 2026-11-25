# Right-of-Way
## Getting Started
### 1. Create a Virtual Environment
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
```bash
python src/graph/build_graph.py
```
**Outputs:**
- data/graph/manhattan_walk_2263.graphml: Complete Manhattan walkable street network saved as a single projected graph (EPSG:2263) for snapping Strava polylines to intersections in map_match.py.
- data/graph/manhattan_edges_2263.parquet: Spatial table of all Manhattan street segments (lengths and geometries in feet) used by score_edges.py to join crime, crash, and park scores.
- data/graph/manhattan_nodes_2263.parquet: Spatial table of all Manhattan intersections paired with the scored edges file in router.py to rebuild the weighted routing graph. 
### 5. Match a Strava Polyline to our EPSG:2263 Manhattan map. 
**Note:** Currently, polyline is hardcoded in the main function 
```bash
python src/graph/map_match.py
```
Translates a raw Strava GPS polyline into street-network node sequences (original_snapped_nodes for Baseline 1 evaluation and waypoints for Dijkstra routing) on the projected Manhattan graph (EPSG:2263), automatically detecting closed loops under 500 feet and splitting them into three routing legs.
### 6. Create routes of 5 baselines and our approach 
**Note:** Currently, polyline is hardcoded in the main function 
```bash
python src/routing/routing.py
```