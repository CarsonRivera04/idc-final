"""Fetch Google walking routes for every row in route_pairs.csv.

Usage (PowerShell):
    $env:GOOGLE_MAPS_API_KEY = "your-key"
    python src/corpus/fetch_routes.py

Usage (macOS / Linux):
    export GOOGLE_MAPS_API_KEY="your-key"
    python src/corpus/fetch_routes.py
"""
import csv
import os
import sys
import time
from pathlib import Path

import requests

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PAIRS_PATH = PROJECT_ROOT / "src" / "corpus" / "route_pairs.csv"
CORPUS_DIR = PROJECT_ROOT / "data" / "corpus"
ROUTES_PATH = CORPUS_DIR / "routes.csv"
POLYLINES_PATH = CORPUS_DIR / "polylines.txt"

ROUTES_URL = "https://routes.googleapis.com/directions/v2:computeRoutes"
# only ask Google for the fields we need
FIELD_MASK = "routes.distanceMeters,routes.polyline.encodedPolyline"
CITY_SUFFIX = ", New York, NY"
ROUTE_COLUMNS = ["route_id", "kind", "origin", "destination", "via", "distance_m", "polyline"]


def place(name):
    # Google geocodes the text, so add the city to avoid matches in other states
    return {"address": name + CITY_SUFFIX}


def fetch_walking_route(api_key, origin, destination, via):
    body = {
        "origin": place(origin),
        "destination": place(destination),
        "travelMode": "WALK",
    }
    # loops pass through their via stops in order and come back to the start
    if via:
        body["intermediates"] = [place(stop) for stop in via.split(";")]

    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": FIELD_MASK,
    }
    response = requests.post(ROUTES_URL, json=body, headers=headers, timeout=30)
    response.raise_for_status()

    routes = response.json().get("routes", [])
    if not routes:
        raise ValueError("Google returned no route")
    route = routes[0]
    return route["polyline"]["encodedPolyline"], route.get("distanceMeters", 0)


def load_finished_ids():
    # lets you rerun the script after an error without paying for the same routes twice
    if not ROUTES_PATH.exists():
        return set()
    with open(ROUTES_PATH, newline="", encoding="utf-8") as f:
        return {row["route_id"] for row in csv.DictReader(f)}


def write_polylines_file():
    # one polyline per line, the format Noah's eda.py reads
    with open(ROUTES_PATH, newline="", encoding="utf-8") as f:
        polylines = [row["polyline"] for row in csv.DictReader(f)]
    POLYLINES_PATH.write_text("\n".join(polylines) + "\n", encoding="utf-8")
    print(f"Wrote {len(polylines)} polylines to {POLYLINES_PATH}")


def main():
    api_key = os.environ.get("GOOGLE_MAPS_API_KEY")
    if not api_key:
        sys.exit("Set the GOOGLE_MAPS_API_KEY environment variable first.")

    with open(PAIRS_PATH, newline="", encoding="utf-8") as f:
        pairs = list(csv.DictReader(f))

    CORPUS_DIR.mkdir(parents=True, exist_ok=True)
    finished = load_finished_ids()
    new_file = not ROUTES_PATH.exists()
    failed = []

    with open(ROUTES_PATH, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=ROUTE_COLUMNS)
        if new_file:
            writer.writeheader()

        for pair in pairs:
            if pair["route_id"] in finished:
                continue
            try:
                polyline_text, distance_m = fetch_walking_route(
                    api_key, pair["origin"], pair["destination"], pair["via"]
                )
            except (requests.RequestException, ValueError, KeyError) as error:
                print(f"{pair['route_id']} failed: {error}")
                failed.append(pair["route_id"])
                continue

            writer.writerow({**pair, "distance_m": distance_m, "polyline": polyline_text})
            f.flush()
            print(f"{pair['route_id']} ok ({distance_m / 1000:.1f} km)")
            # small pause so we stay far below Google's rate limit
            time.sleep(0.2)

    write_polylines_file()
    if failed:
        print(f"{len(failed)} routes failed: {', '.join(failed)}. Run the script again to retry them.")


if __name__ == "__main__":
    main()
