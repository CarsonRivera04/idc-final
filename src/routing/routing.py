from __future__ import annotations

import sys

from pathlib import Path
from typing import Any

import pandas as pd
import geopandas as gpd
import networkx as nx
import numpy as np
import osmnx as ox

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.graph.map_match import snap_strava_to_graph



DEFAULT_WEIGHTS = {"w_c": 0.40, "w_t": 0.35, "w_q": 0.25}
MODEL_WEIGHTS = {
    "B2_Shortest": "cost_shortest",
    "B3_Happy_Only": "cost_happy",
    "B4_Crime_Only": "cost_crime",
    "B5_Traffic_Only": "cost_traffic",
    "Ours_RightOfWay": "cost_row",
}

def _indexed_geodataframes(
    nodes_gdf: gpd.GeoDataFrame, edges_gdf: gpd.GeoDataFrame
) -> tuple[gpd.GeoDataFrame, gpd.GeoDataFrame]:
    """Ensure OSMnx receives node and edge frames indexed by graph identifiers."""
    if nodes_gdf.index.name != "osmid":
        if "osmid" in nodes_gdf.columns:
            nodes_gdf = nodes_gdf.set_index("osmid")
        else:
            nodes_gdf.index.name = "osmid"
    if list(edges_gdf.index.names) != ["u", "v", "key"]:
        if all(name in edges_gdf.columns for name in ("u", "v", "key")):
            edges_gdf = edges_gdf.set_index(["u", "v", "key"])
        elif edges_gdf.index.nlevels == 3:
            edges_gdf = edges_gdf.copy()
            edges_gdf.index = edges_gdf.index.set_names(["u", "v", "key"])
        else:
            raise ValueError("Edges must be indexed by (u, v, key).")
    return nodes_gdf, edges_gdf

def compute_edge_costs(
    graph: nx.MultiDiGraph,
    lam: float = 1.0,
    w_c: float = 0.40,
    w_t: float = 0.35,
    w_q: float = 0.25,
) -> None:
    """Add shortest, single-attribute, and combined objective costs to edges."""

    # loop through each street edge (u, v, key)
    # data is the dict for each edge holding length, 
    # c,t,q score 
    for _, _, _, data in graph.edges(keys=True, data=True):
        length = float(data.get("length", 0.0) or 0.0)
        crime = float(data.get("C_score", 0.0) or 0.0)
        traffic = float(data.get("T_score", 0.0) or 0.0)
        happy = float(data.get("Q_score", 0.0) or 0.0)

        # write new keys in each edge's data dict on the 
        # cost of each metric 
        data["cost_shortest"] = length
        data["cost_happy"] = length * (1.0 + lam * happy)
        data["cost_crime"] = length * (1.0 + lam * crime)
        data["cost_traffic"] = length * (1.0 + lam * traffic)

        # our metric of combining all 3 penalities scaled 
        # by lambda (detour tolerance)
        data["cost_row"] = length * (
            1.0 + lam * (w_c * crime + w_t * traffic + w_q * happy)
        )

def extract_route_edges(
    graph: nx.MultiDiGraph, node_path: list[int], weight_attr: str
) -> gpd.GeoDataFrame:
    """Return the ordered minimum-cost traversed edge for each node pair."""
    records: list[dict[str, Any]] = []

    # for each intersection pairings, select the parallel edge 
    # minimized for weight 
    for u, v in zip(node_path[:-1], node_path[1:]):
        parallel = graph.get_edge_data(u, v)
        if not parallel:
            raise nx.NetworkXNoPath(f"No edge exists from {u} to {v}.")
        key, data = min(
            parallel.items(),
            key=lambda item: float(item[1].get(weight_attr, item[1].get("length", 0.0))),
        )

        # appends winning edge into list 
        records.append({"u": u, "v": v, "key": key, **data})

    # grab first edge in graph 
    first_edge = next(iter(graph.edges(keys=True, data=True)), None)

    columns = ["u", "v", "key"]

    if first_edge is not None:
        columns.extend(first_edge[3].keys())
    if "geometry" not in columns:
        columns.append("geometry")

    # Empty paths need an explicit geometry column before a CRS can be assigned.
    if not records:
        return gpd.GeoDataFrame(
            {column: gpd.GeoSeries([], crs=graph.graph.get("crs", "EPSG:2263"))
             if column == "geometry" else [] for column in columns},
            geometry="geometry",
            crs=graph.graph.get("crs", "EPSG:2263"),
        )

    return gpd.GeoDataFrame(
        records,
        geometry="geometry" if "geometry" in records[0] else None,
        crs=graph.graph.get("crs", "EPSG:2263"),
    )

class DijkstraRouter: 
    """Load the projected street graph and route all six evaluation models."""
    def __init__(self):
        osmnx_dir = PROJECT_ROOT / "data" / "graph" / "osmnx"
        processed_dir = PROJECT_ROOT / "data" / "graph" / "processed"
        nodes_path = processed_dir / "manhattan_nodes_2263.parquet"

        # we are only scoring the edges so this is actually just the original file 
        # we copy the nodes over from raw graph to processed 
        if not nodes_path.exists():
            nodes_path = osmnx_dir / "manhattan_nodes_2263.parquet"

        # use either the scored edges or default edges as backup 
        scored_path = processed_dir / "scored_edges_2263.parquet"
        if scored_path.exists():
            print('Using scored edges parquet file')
            edges_path = scored_path
            mock_scores = False
        else:
            print('Using unscored edges backup parquet file')
            edges_path = osmnx_dir / "manhattan_edges_2263.parquet"
            mock_scores = True

        if not nodes_path.exists():
            raise FileNotFoundError(f"Node parquet file not found: {nodes_path}")
        if not edges_path.exists():
            raise FileNotFoundError(f"Edges parquet file not found: {edges_path}")

        
        # loads nodes and edges as geodataframes and ensures 
        # nodes indexed by osmid and edges indexed by (u, v, key)
        nodes_gdf = gpd.read_parquet(nodes_path)
        edges_gdf = gpd.read_parquet(edges_path)
        nodes_gdf, edges_gdf = _indexed_geodataframes(nodes_gdf, edges_gdf)

        # if scored edges isn't available mock random 0-1 c, t, q vals 
        if mock_scores:
            rng = np.random.default_rng(seed=42)
            for column in ("C_score", "T_score", "Q_score"):
                edges_gdf[column] = rng.random(len(edges_gdf), dtype=np.float64)
            
        # gaurantees columns exist and replaces NaN vals with 0.0 
        for column in ("length", "C_score", "T_score", "Q_score"):
            if column not in edges_gdf:
                edges_gdf[column] = 0.0
            edges_gdf[column] = edges_gdf[column].astype("float64").fillna(0.0)
        nodes_gdf = nodes_gdf.set_crs("EPSG:2263", allow_override=True)
        edges_gdf = edges_gdf.set_crs("EPSG:2263", allow_override=True)

        # creates MultiDiGraph from nodes and edges tables 
        self.G = ox.graph_from_gdfs(nodes_gdf, edges_gdf)
        self.G.graph["crs"] = "EPSG:2263"
        self.nodes_gdf = nodes_gdf
        self.edges_gdf = edges_gdf
        self.compute_edge_costs()

    def compute_edge_costs(
        self, lam: float = 1.0, w_c: float = 0.40, w_t: float = 0.35, w_q: float = 0.25
    ) -> None:
        """Compute model costs on the loaded graph."""
        compute_edge_costs(self.G, lam=lam, w_c=w_c, w_t=w_t, w_q=w_q)

    def route_from_waypoints(
        self,
        waypoints: list[int],
        original_snapped_nodes: list[int] | None = None,
        lam: float = 1.0,
        weights: dict[str, float] | None = None,
    ) -> dict[str, dict[str, Any]]:
        """Route each model through sequential waypoints and return edge frames."""

        # start and end point of route would be 2 waypoints 
        # a loop would have 4 for the 3 legs 
        if len(waypoints) < 2:
            raise ValueError(
                "At least two distinct graph waypoints are required; "
                "the polyline may be outside the loaded graph coverage."
            )

        # use passed in weights or defaults as fallback to 
        # compute edge weights 
        selected_weights = DEFAULT_WEIGHTS.copy()
        if weights: 
            selected_weights.update(weights)
        self.compute_edge_costs(lam=lam, **selected_weights)

        # join the separately routed legs into one continuous node list 
        def stitch(weight: str) -> list[int]:
            path: list[int] = []
            for start, end in zip(waypoints[:-1], waypoints[1:]):
                leg = nx.shortest_path(self.G, start, end, weight=weight)
                path.extend(leg if not path else leg[1:])
            return path

        results: dict[str, dict[str, Any]] = {}

        # use nodes constructed from strava polyline if available 
        baseline_nodes = original_snapped_nodes or []

        # baseline from strava route 
        results["B1_Strava"] = {
            "nodes": baseline_nodes,
            "edges_gdf": extract_route_edges(self.G, baseline_nodes, "length"),
        }

        # routes each waypoint to waypoint path for each baseline + 
        # our approach
        for name, weight in MODEL_WEIGHTS.items():
            nodes = stitch(weight)
            results[name] = {"nodes": nodes, "edges_gdf": extract_route_edges(self.G, nodes, weight)}

        return results

    # routing when we only have the polyline and not the waypoints 
    def route_from_polyline(
        self,
        encoded_polyline: str,
        lam: float = 1.0,
        weights: dict[str, float] | None = None,
    ) -> dict[str, dict[str, Any]]:
        """Snap a Strava polyline, then route all models through its waypoints."""
        snapped = snap_strava_to_graph(self.G, encoded_polyline)
        if len(set(snapped["waypoints"])) < 2:
            raise ValueError(
                "The polyline snapped to fewer than two distinct graph nodes. "
                "It may be outside the loaded graph coverage or too short to route."
            )
        return self.route_from_waypoints(
            snapped["waypoints"],
            original_snapped_nodes=snapped["original_snapped_nodes"],
            lam=lam,
            weights=weights,
        )
    
if __name__ == "__main__":
    router = DijkstraRouter()
    routes = router.route_from_polyline("o|ywFbykbMwRsMiE`MiGuEtD{KeOcL", lam=1.5)
    # routes = router.route_from_polyline("ws{wFn~kbMuV{PgCpHoJaHxBcHwByA}F`RiWgQ", lam=1.5)
    # routes = router.route_from_polyline("s}r~FbmavOoQPNl]}LDYaN", lam=1.5)
    for _, _, _, edge in router.G.edges(keys=True, data=True):
        for attribute in ("length", "C_score", "T_score", "Q_score"):
            assert isinstance(edge[attribute], float)
    for model, route in routes.items():
        distance = float(route["edges_gdf"].get("length", []).sum())
        print(f"{model}: {len(route['nodes'])} nodes, {distance:.1f} feet")

    colors = {
        "B1_Strava": "#808080",       # Gray
        "B2_Shortest": "#FF0000",     # Red
        "B3_Happy_Only": "#2ECC71",   # Green
        "B4_Crime_Only": "#9B59B6",   # Purple
        "B5_Traffic_Only": "#E67E22", # Orange
        "Ours_RightOfWay": "#0066FF", # Blue
    }

    layers = []
    for model, route in routes.items():
        gdf = route["edges_gdf"].to_crs("EPSG:4326").copy()
        gdf["model"] = model
        gdf["stroke"] = colors[model]
        gdf["stroke-width"] = 5 if model == "Ours_RightOfWay" else 3
        layers.append(gdf[["model", "length", "C_score", "T_score", "Q_score", "stroke", "stroke-width", "geometry"]])

    combined = gpd.GeoDataFrame(pd.concat(layers, ignore_index=True), crs="EPSG:4326")
    combined.to_file("test_routes.geojson", driver="GeoJSON")
    print("Saved test_routes.geojson")