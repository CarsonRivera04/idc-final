import networkx as nx
import geopandas as gpd
import osmnx as ox
import polyline
from shapely.geometry import Point


def decode_and_project_polyline(encoded_str: str) -> gpd.GeoSeries:
  """Decodes a Strava summary_polyline (lat, lon) and projects it to EPSG:2263 (X, Y feet)."""

  # polyline.decode returns [(lat, lon), ...]
  lat_lon_pts = polyline.decode(encoded_str)

  # Shapely Point expects (lon, lat) -> (X, Y)
  points_epsg_4326 = [Point(lon, lat) for lat, lon in lat_lon_pts]
  gs_epsg_4326 = gpd.GeoSeries(points_epsg_4326, crs="EPSG:4326")

  # Reproject to match the graph's EPSG:2263 coordinate system
  return gs_epsg_4326.to_crs("EPSG:2263")

def snap_strava_to_graph(G_proj, encoded_str: str):
  """Snap a Strava polyline to a graph and derive scoring path and route waypoints.

  Translates a raw Strava GPS polyline into street-network node sequences 
  (original_snapped_nodes for Baseline 1 evaluation and waypoints for Dijkstra routing) on the projected Manhattan graph (EPSG:2263), 
  automatically detecting closed loops under 500 feet and splitting them into three routing legs.
  """
  pts_2263 = decode_and_project_polyline(encoded_str)
  if pts_2263.empty:
    raise ValueError("The encoded polyline contains no coordinates.")

  xs = pts_2263.x.to_numpy()
  ys = pts_2263.y.to_numpy()
  snapped_nodes = ox.nearest_nodes(G_proj, X=xs, Y=ys)

  # Preserve route order while removing repeated consecutive snaps.
  dedup_nodes = []
  for node in snapped_nodes:
    if not dedup_nodes or node != dedup_nodes[-1]:
      dedup_nodes.append(node)

  # Reconstruct each segment in graph space for Baseline 1 scoring.
  original_path_nodes = [dedup_nodes[0]]
  for u, v in zip(dedup_nodes[:-1], dedup_nodes[1:]):
    try:
      segment = nx.shortest_path(G_proj, u, v, weight="length")
    except (nx.NetworkXNoPath, nx.NodeNotFound):
      # Do not fabricate a connection across disconnected graph components.
      continue
    original_path_nodes.extend(segment[1:])

  is_loop = pts_2263.iloc[0].distance(pts_2263.iloc[-1]) < 500.0
  if is_loop and len(dedup_nodes) >= 6:
    idx_1 = len(dedup_nodes) // 3
    idx_2 = (2 * len(dedup_nodes)) // 3
    waypoints = [
      dedup_nodes[0],
      dedup_nodes[idx_1],
      dedup_nodes[idx_2],
      dedup_nodes[-1],
    ]
  else:
    waypoints = [dedup_nodes[0], dedup_nodes[-1]]

  return {
    "original_snapped_nodes": original_path_nodes,
    "waypoints": waypoints,
    "is_loop": is_loop,
  }


if __name__ == "__main__":
  G_proj = ox.load_graphml("data/graph/manhattan_walk_2263.graphml")

  # Example sample polyline in Lower Manhattan.
  sample_poly = "o|ywFbykbMwRsMiE`MiGuEtD{KeOcL"
  result = snap_strava_to_graph(G_proj, sample_poly)

  print("Is loop:", result["is_loop"])
  print("Waypoints:", result["waypoints"])
  print("Snapped original node count:", len(result["original_snapped_nodes"]))
