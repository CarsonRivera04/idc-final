# Slides 2 and 3 (draft content)

## Slide 2: Data Sources and Preprocessing

**Title:** Four city datasets, scored onto 55,040 street segments

| Layer | Source (NYC Open Data) | Used on the Manhattan network |
| :--- | :--- | :--- |
| Crime | NYPD Complaint Data, 2024–2025 | 64,087 street-relevant complaints |
| Traffic | Motor Vehicle Collisions, 2024–2025 | 3,494 pedestrian crashes (3,589 injured, 49 killed) |
| Parks | Parks Properties | 396 park properties |
| Restrooms | Public Restrooms (operational) | 225 within 150 ft of the network |

**Pipeline:** download → filter → project to EPSG:2263 (feet) → 150 ft buffer per segment → normalize to [0, 1]

**Key choices**
- Indoor complaints removed; 11 offense types kept, weighted 1–3 by severity
- Crashes weighted injured + 5 × killed
- C and T: weighted count per buffer area, capped at the 95th percentile
- Q: `1 − exp(−distance / 200 m)` to the nearest park or restroom

**Say (about 1 minute):** We score every segment of OpenStreetMap's Manhattan walk network from zero to one on three penalties. Crime is filtered to incidents that can affect someone outdoors, crashes count only those that hurt pedestrians, and quality of life decays with distance from a park or restroom.

## Slide 3: Data Analysis and Key Insights

**Title:** Safe from crime is not the same as safe from traffic

**Figure:** `reports/figures/hotspot_overlap_map.png`

- Only **36%** of the top-10% crime segments are also top-10% pedestrian-crash segments
- Crime and crash scores are moderately correlated (r = 0.47)
- Park and restroom access is nearly unrelated to either (r = 0.05 crime, 0.14 crash)

**Say (about 1 minute):** The two kinds of hotspot overlap more than chance, especially in Midtown, but most high-crime segments are not high-crash segments. Distance to parks tells us almost nothing about either. A router that optimizes one layer would miss the others, which is why we combine three.

## Limits (mention if asked, or on Slide 8)

- Reported complaints are not all crime; 2024–2025 only
- No pedestrian-volume adjustment, so busy streets look riskier
- OSM sidewalk geometry and NYPD/crash geocoding are approximate
- Severity weights and the 95th-percentile cap are our choices and were not tuned or tested for sensitivity

## Do not use yet

`strava_crash_exposure.png` rests on **2 routes**. They spend less length on crash hotspots (2.5%) than the network overall (8.8%), the opposite of what `PLAN.md` expected, and two routes cannot support either claim. Rerun with Luis's corpus:

```bash
python src/scoring/eda.py path/to/polylines.txt
```
