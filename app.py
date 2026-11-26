import math

import folium
import streamlit as st
from streamlit_folium import st_folium


st.set_page_config(page_title="Right-of-Way Route Explorer", layout="wide")

st.title("Right-of-Way Route Explorer")
st.caption(
    "Compare route options by balancing traffic safety, crime safety, and "
    "quality of life."
)

with st.sidebar:
    st.header("Route settings")
    with st.form("route_settings"):
        encoded_polyline = st.text_area(
            "Manhattan polyline",
            placeholder="Paste an encoded Strava polyline",
            help="Paste a polyline for a route in Manhattan.",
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
            st.session_state["submitted_route_settings"] = {
                "polyline": encoded_polyline.strip(),
                "lambda": lam,
                "crime_weight": w_c,
                "traffic_weight": w_t,
                "quality_weight": w_q,
            }
            st.success("Settings accepted. Route generation will be connected next.")

st.header("Route map")
st.caption("Route overlays will appear here after routing is connected.")
manhattan_map = folium.Map(
    location=[40.7831, -73.9712],
    zoom_start=12,
    control_scale=True,
)
st_folium(
    manhattan_map,
    height=560,
    key="manhattan_route_map",
    returned_objects=[],
)

st.header("Route comparison")
st.caption("Route metrics will appear here after routing and scoring are connected.")
st.dataframe(
    {
        "Route": [],
        "Distance": [],
        "Crime exposure": [],
        "Crash risk": [],
        "Quality-of-life coverage": [],
        "Detour": [],
    },
    hide_index=True,
    width="stretch",
)