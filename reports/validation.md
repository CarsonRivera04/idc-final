# Edge-case validation (Nov 26)

Reproduce with `python src/scoring/validate.py`.

## Scored graph

All pass: index matches the unscored edges (110,102 rows), no NaN, all scores in [0, 1].
17.2% of edges have `C_score == 0` and 53.5% have `T_score == 0`.

| Area | Edges | Mean C | Mean T | Mean Q |
| :--- | ---: | ---: | ---: | ---: |
| Whole network | 110,102 | 0.215 | 0.161 | 0.335 |
| Central Park | 4,344 | 0.034 | 0.016 | 0.000 |
| Bridge-tagged | 942 | 0.083 | 0.078 | 0.229 |
| Roosevelt Island | 1,750 | 0.093 | 0.167 | 0.510 |
| Randalls/Wards Island | 584 | 0.237 | 0.103 | 0.266 |

Governors Island has no edges in the walk graph.

## Routing

- The graph is one strongly connected component.
- At `lam=0`, Right-of-Way equals the shortest path on both in-coverage samples.
- Detours are small on these short samples: +0.3% at `lam=1.5`, up to +2.5% at `lam=5`.
- Brooklyn Bridge approach, Marble Hill and a densely sampled Central Park loop route.

## Problems to report (in `src/routing` and `src/graph`, not changed)

1. **Routes outside Manhattan are accepted.** A Brooklyn line 16,219 ft from the nearest node returns a 3,176 ft route.
   `ox.nearest_nodes` always returns a node. The "outside coverage" error only fires if every waypoint snaps to the same node.
2. **The third sample polyline in `routing.py` is in Chicago** (41.88, -87.67).
3. **Sparse loops are rejected.** A 5-point Central Park loop raises "fewer than two distinct graph nodes": with fewer than 6
   snapped nodes it is not split, so start and end are the same node. The same loop with more points routes.

The suspected gap from `map_match.py` skipping an unconnected segment cannot happen on the current graph, because it is strongly connected.

**For Luis:** filter the route corpus with `in_coverage` from `src/scoring/eda.py` before benchmarking.
