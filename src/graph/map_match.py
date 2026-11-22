import geopandas as gpd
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