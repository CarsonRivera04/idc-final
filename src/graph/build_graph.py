import pandas as pd
import osmnx as ox

ox.settings.log_console = True

# download OpenStreetMap walkable street network for Manhattan in EPSG:4326 
G_epsg_4326 = ox.graph_from_place(
    "Manhattan, New York, USA",
    network_type="walk",
    simplify=True,
)

# project graph to EPSG:2263 (US Survey Feet) for accurate distance buffering 
G_epsg_2263 = ox.project_graph(G_epsg_4326, to_crs="EPSG:2263")

# Keep the projected graph for map matching and route generation.
ox.save_graphml(G_epsg_2263, filepath="data/graph/osmnx/manhattan_walk_2263.graphml")

# convert graph to node and edge GeoPandas GeoDataFrames 
nodes, edges = ox.graph_to_gdfs(G_epsg_2263)

# simplify=True merges consecutive ways between two major 
# intersections into a single graph edge and combines all 
# of their original osmid integers into a list. PyArrow 
# expects a consistent data type for each column, so we convert
# lists into comma-separated strings 
for df in (nodes, edges):
    for col in df.columns:
        if col != "geometry" and df[col].dtype == "object":
            df[col] = df[col].apply(
                lambda x: ", ".join(map(str, x))
                if isinstance(x, list)
                else (str(x) if pd.notna(x) else None)
            )

edges.to_parquet("data/graph/osmnx/manhattan_edges_2263.parquet")
nodes.to_parquet("data/graph/osmnx/manhattan_nodes_2263.parquet")

print(f"Saved {len(nodes):,} nodes and {len(edges):,} edges.")
