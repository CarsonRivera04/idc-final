# Benchmark results

Main comparison and ablation use lambda = 1.5. Values are averages over all routes.

## Main comparison

| model | length_km | crime_per_km | crash_per_km | qol_pct | composite | detour_pct | routes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B1_Strava | 1.89 | 219.40 | 12.52 | 86.35 | 70.24 | 25.18 | 182 |
| B2_Shortest | 1.46 | 233.55 | 12.73 | 83.61 | 70.35 | 0.00 | 182 |
| B3_Happy_Only | 1.49 | 224.23 | 12.48 | 87.55 | 72.11 | 2.13 | 182 |
| Ours_RightOfWay | 1.49 | 184.64 | 10.03 | 84.74 | 75.72 | 2.06 | 182 |

## Ablation

| model | length_km | crime_per_km | crash_per_km | qol_pct | composite | detour_pct | routes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B4_Crime_Only | 1.51 | 166.54 | 10.48 | 82.52 | 75.42 | 3.53 | 182 |
| B5_Traffic_Only | 1.50 | 194.59 | 9.03 | 83.35 | 75.14 | 3.05 | 182 |
| Ours_RightOfWay | 1.49 | 184.64 | 10.03 | 84.74 | 75.72 | 2.06 | 182 |

## Lambda sensitivity (Right-of-Way vs. shortest path)

| lambda | detour_pct | crime_reduction_pct | crash_reduction_pct | composite_gain |
| --- | --- | --- | --- | --- |
| 0.0 | 0.00 | 0.00 | 0.00 | 0.00 |
| 0.5 | 0.39 | 13.00 | 13.78 | 3.34 |
| 1.0 | 0.99 | 17.38 | 17.03 | 4.33 |
| 1.5 | 2.06 | 20.94 | 21.20 | 5.37 |
| 2.0 | 2.53 | 22.21 | 22.55 | 5.74 |
| 3.0 | 4.52 | 26.35 | 27.90 | 6.91 |
| 5.0 | 7.26 | 29.85 | 30.82 | 8.02 |
