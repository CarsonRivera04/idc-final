import math
from pathlib import Path
from threading import Lock

import folium
import networkx as nx
import streamlit as st
from streamlit_folium import st_folium

from src.routing.routing import DijkstraRouter


PROJECT_ROOT = Path(__file__).resolve().parent
SCORED_EDGES_PATH = (
    PROJECT_ROOT / "data" / "graph" / "processed" / "scored_edges_2263.parquet"
)

ROUTE_LABELS = {
    "B1_Strava": "Original Strava",
    "B2_Shortest": "Shortest",
    "B3_Happy_Only": "Happy-only",
    "B4_Crime_Only": "Crime-only",
    "B5_Traffic_Only": "Crash-only",
    "Ours_RightOfWay": "Right-of-Way",
}
ROUTE_COLORS = {
    "B1_Strava": "#808080",
    "B2_Shortest": "#FF0000",
    "B3_Happy_Only": "#2ECC71",
    "B4_Crime_Only": "#9B59B6",
    "B5_Traffic_Only": "#E67E22",
    "Ours_RightOfWay": "#0066FF",
}


@st.cache_resource
def get_routing_resources():
    return DijkstraRouter(), Lock()


def build_route_map(routes):
    route_map = folium.Map(
        location=[40.7831, -73.9712],
        zoom_start=12,
        control_scale=True,
    )
    route_bounds = []

    for route_id, label in ROUTE_LABELS.items():
        result = routes.get(route_id)
        if result is None:
            raise ValueError(f"The router did not return the {label} route.")

        edges = result["edges_gdf"]
        color = ROUTE_COLORS[route_id]
        layer_label = (
            f'<span style="display:inline-block;width:12px;height:12px;'
            f'margin-right:6px;background:{color};border:1px solid {color};'
            f'"></span>{label}'
        )
        route_layer = folium.FeatureGroup(
            name=layer_label, overlay=True, show=True
        )

        if not edges.empty:
            edges_wgs84 = edges.to_crs("EPSG:4326")
            min_x, min_y, max_x, max_y = edges_wgs84.total_bounds
            route_bounds.append((min_x, min_y, max_x, max_y))

            line_weight = 6 if route_id == "Ours_RightOfWay" else 4
            folium.GeoJson(
                edges_wgs84.to_json(),
                style_function=lambda _feature, color=color, weight=line_weight: {
                    "color": color,
                    "weight": weight,
                    "opacity": 0.9,
                },
            ).add_to(route_layer)

        route_layer.add_to(route_map)

    folium.LayerControl(collapsed=False).add_to(route_map)

    if route_bounds:
        min_x = min(bounds[0] for bounds in route_bounds)
        min_y = min(bounds[1] for bounds in route_bounds)
        max_x = max(bounds[2] for bounds in route_bounds)
        max_y = max(bounds[3] for bounds in route_bounds)
        route_map.fit_bounds([[min_y, min_x], [max_y, max_x]], padding=[24, 24])

    return route_map


st.set_page_config(page_title="Right-of-Way Route Explorer", layout="wide")

st.title("Right-of-Way Route Explorer")
st.caption(
    "Compare route options by balancing traffic safety, crime safety, and "
    "quality of life."
)

if not SCORED_EDGES_PATH.exists():
    st.warning(
        "Scored edge data is not available. The router will use seeded demo scores, "
        "so safety and quality-of-life route choices are for demonstration only."
    )

with st.sidebar:
    st.header("Route settings")
    with st.form("route_settings"):
        encoded_polyline = st.text_area(
            "Manhattan polyline",
            placeholder="Paste an encoded Strava polyline",
            help="Paste an encoded polyline for a route in Manhattan.",
        )
        lam = st.number_input(
            "Detour sensitivity (λ)",
            min_value=0.0,
            max_value=5.0,
            value=1.5,
            step=0.1,
            help="Higher values allow a larger detour to prioritize the selected weights.",
        )

        st.subheader("Priority weights")
        st.caption("Weights must add up to 1.00.")
        w_c = st.number_input(
            "Crime safety",
            min_value=0.0,
            max_value=1.0,
            value=0.40,
            step=0.01,
            format="%.2f",
        )
        w_t = st.number_input(
            "Traffic safety",
            min_value=0.0,
            max_value=1.0,
            value=0.35,
            step=0.01,
            format="%.2f",
        )
        w_q = st.number_input(
            "Quality of life",
            min_value=0.0,
            max_value=1.0,
            value=0.25,
            step=0.01,
            format="%.2f",
        )
        weight_total = w_c + w_t + w_q
        st.caption(f"Weight total: **{weight_total:.2f}**")
        run_routes = st.form_submit_button("Run with these settings", type="primary")

if run_routes:
    if not encoded_polyline.strip():
        st.error("Enter a Manhattan polyline to continue.")
    elif not math.isclose(weight_total, 1.0, rel_tol=0.0, abs_tol=1e-6):
        st.error("Adjust the three weights so their total is exactly 1.00.")
    else:
        st.session_state.pop("route_results", None)
        try:
            with st.spinner("Loading the graph and calculating all six routes..."):
                router, routing_lock = get_routing_resources()
                with routing_lock:
                    route_results = router.route_from_polyline(
                        encoded_polyline.strip(),
                        lam=lam,
                        weights={"w_c": w_c, "w_t": w_t, "w_q": w_q},
                    )
        except (
            FileNotFoundError,
            IndexError,
            ValueError,
            nx.NetworkXException,
        ) as error:
            st.error(f"Could not calculate routes: {error}")
        else:
            st.session_state["route_results"] = route_results
            st.session_state["route_run_number"] = (
                st.session_state.get("route_run_number", 0) + 1
            )

if "route_results" in st.session_state:
    st.header("Route map")
    st.caption("Use the layer control in the map to show or hide each route.")
    route_map = build_route_map(st.session_state["route_results"])
    st_folium(
        route_map,
        height=600,
        key=f"route-map-{st.session_state.get('route_run_number', 0)}",
        returned_objects=[],
    )
else:
    st.info("Enter a route and select Run with these settings to display the six routes.")
