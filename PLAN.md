# Right-of-Way: Execution Plan & Team Allocation
**Presentation Date:** 12/03
**Slides Due:** 12/01
**Target Completion:** November 30, 2026 (He said slides must be turned in 48 hours before presentation time so this is the night before that)

---

## 1. What We Are Doing Now (Updated Architecture)
Instead of relying on external routing APIs (Google/Mapbox) to generate a few guesses and grading them afterward, we are modeling **Manhattan's pedestrian street network as a custom weighted graph** (`OSMnx` + `NetworkX`). 

### Core Pipeline
1. **Spatial Graph & Municipal Layers (`EPSG:2263`):**
   * Download Manhattan's walking street network (`network_type='walk'`).
   * Project all geometries to **EPSG:2263** (New York Long Island ftUS) so buffer distances are exact in feet.
   * Score every street edge $e$ on a normalized $[0, 1]$ penalty scale per unit length across three NYC Open Data layers:
     * **$C(e)$ Local Crime:** Severity-weighted NYPD complaint incidents within a 150-ft buffer of the street segment.
     * **$T(e)$ Traffic Safety:** NYC DOT Vision Zero pedestrian injuries/fatalities within a 150-ft buffer.
     * **$Q(e)$ Quality of Life:** Inverted distance-decay score based on proximity to NYC Parks and Public Restrooms (parks/amenities = low penalty).

2. **Multi-Objective Optimal Routing:**
   * Compute optimal walking/running routes using Dijkstra's algorithm (`nx.shortest_path`) with a tunable detour parameter $\lambda$:
     $$\text{Cost}(e) = \text{Length}(e) \cdot \Big(1 + \lambda \big(w_c C(e) + w_t T(e) + w_q Q(e)\big)\Big)$$
   * **Loop Handling:** For circular Strava runs, split the route at its midpoint/waypoints so the router preserves the neighborhood loop while shifting onto safer, greener parallel avenues.

3. **Baselines, Ablations & Metrics (Evaluated on 150–200 Manhattan Strava Routes):**
   * **Baselines (Main Comparison):**
     1. *B1 – Original Strava Route* (human baseline)
     2. *B2 – Shortest Path* (distance-only baseline, $\lambda = 0$)
     3. *B3 – Happy-Only Route* (scenic/QoL-only baseline, $Q(e)$ only)
   * **Ablation Study (Component Removal):**
     * *Crime-Only Route* ($C(e)$ only) vs. *Crash-Only Route* ($T(e)$ only) vs. *Full Right-of-Way* ($C + T + Q$).
   * **Evaluation Metrics:** Crime Exposure Index (incidents/km), Crash Risk Index (crashes/km), QoL Coverage (% within 200m of park/restroom), Composite Route Score (0–100), and Detour Overhead (% extra distance).

4. **Tangible Deliverable (Streamlit + Folium App):**
   * An interactive web dashboard where users select a preset route or paste an encoded Strava polyline, adjust the $\lambda$ detour slider, and visually compare all baseline routes against **Right-of-Way** alongside a live scorecard.

---

## 2. Team Allocation (3-Person Split)

### Carson — Graph Engine, Routing Logic & Dashboard UI
* **Graph Setup:** Pull Manhattan pedestrian network via `OSMnx`, project to `EPSG:2263`, and build the Strava polyline decoder + map-matching (`ox.nearest_edges`) to snap routes onto graph nodes/edges.
* **Routing & Baselines:** Implement the weighted Dijkstra router for **Right-of-Way** plus all baseline/ablation weight configurations (Shortest, Happy-Only, Crime-Only, Crash-Only) and loop waypoint splitting.
* **Interactive Deliverable:** Build the `Streamlit` + `Folium` web app (polyline input, $\lambda$ slider, multi-route map overlay, and comparison scorecard) and deploy to Streamlit Community Cloud.
* **Slides:** Draft **Slide 1** (Problem/Motivation), **Slide 4** (Method/Framework), and **Slide 5** (Evaluation Setup).

### Noah — Data Engineering, Spatial Joins & EDA
* **Dataset Ingestion:** Download and clean 2024–2025 NYC Open Data sources (NYPD Complaint Data, NYC DOT Vision Zero Collisions, NYC Parks & Public Restrooms).
* **Edge Scoring Pipeline:** Run `GeoPandas` spatial joins and buffers in `EPSG:2263` to attach normalized $C(e)$, $T(e)$, and $Q(e)$ scores to every street edge; export the scored graph (`GraphML`/`Parquet`) for Carson and Luis.
* **Exploratory Data Analysis (EDA):** Generate spatial insights proving why all three layers are needed (e.g., showing that crime hotspots and pedestrian crash corridors do not fully overlap, and popular Strava routes often traverse high-injury avenues).
* **Slides:** Draft **Slide 2** (Data Sources & Preprocessing) and **Slide 3** (Data Analysis & Key Insights).

### Luis — Test Corpus, Benchmarking, Ablations & Final Deck
* **Test Corpus & Metrics:** Curate 150–200 Manhattan Strava walking/running polylines and write the standardized metric functions (Crime/km, Crashes/km, QoL %, Composite Score, Detour %). **NOTE:** <ins>This part is a little tricky, but I have two potential resources/ideas if you need. I have a strava API from another project, but you can't get other people's polylines unless they authenticate but there might be some other way with strava. Otherwise you can get a demo google maps API which can generate a polyline from an origin and destination. Maybe, you can ask llm to generate ~100 origin destination pairs in Manhattan and get all of those polylines (I suspect this is easier than trying to scrape from Strava but lmk if you want my key) </ins>
* **Benchmarking & Sensitivity Analysis:** Run the full evaluation across all 150–200 routes comparing Right-of-Way against B1–B3 and the Crime-Only/Crash-Only ablations; run the $\lambda$ sensitivity sweep (detour % vs. safety gain).
* **Visuals & Presentation Assembly:** Generate publication-ready comparison tables, sensitivity curves, and case-study maps; assemble the final **8-slide deck** following Prof. Wang's style guidelines and coordinate the 8-minute team rehearsal.
* **Slides:** Draft **Slide 6** (Main Results), **Slide 7** (Ablation & Sensitivity Analysis), and **Slide 8** (Lessons Learned & Future Work).

---

## 3. 13-Day Sprint Schedule (Nov 18 – Nov 30)

| Window | Milestone | Key Deliverables |
| :--- | :--- | :--- |
| **Nov 18 – Nov 20**<br>*(Days 1–3)* | **Data & Graph Ready** | • **Noah:** Cleaned NYC Open Data CSVs/Parquets in `EPSG:2263`.<br>• ~~**Carson:** Cached Manhattan `OSMnx` walk graph + Strava polyline snapper.<br>•~~ **Luis:** GitHub repo initialized + 150–200 Manhattan test routes collected. |
| **Nov 21 – Nov 24**<br>*(Days 4–7)* | **Core Engine & EDA** | • **Noah:** Scored Manhattan graph exported with $C(e), T(e), Q(e)$ edge weights + EDA charts.<br>• ~~**Carson:** Dijkstra router working across all 5 route modes (Ours + Baselines/Ablations).<br>•~~ **Luis:** Evaluation metric suite tested on sample routes. |
| **Nov 25 – Nov 27**<br>*(Days 8–10)* | **Experiments & Dashboard** | • **Luis:** Full benchmark table, ablation comparison, and $\lambda$ sensitivity curve completed.<br>• **Carson:** Streamlit + Folium interactive app running and deployed.<br>• **Noah:** Edge-case validation (bridges, Central Park paths) and dataset summary stats. |
| **Nov 28 – Nov 30**<br>*(Days 11–13)* | **Slides & Rehearsal** | • **All:** Complete 8-slide presentation (1 min/slide pacing), capture high-res dashboard visuals for Slide 6, rehearse 8-minute talk + Q&A, and submit slides 2 days early. |