import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pydeck as pdk
import streamlit as st

from ui import AQI_COLORS, apply_theme

st.set_page_config(page_title="AirPulse | Heatmap", page_icon="🗺️", layout="wide")
apply_theme(__file__)

DATA = Path(__file__).resolve().parents[1] / "data"
ID_NAMES = ["zone_id", "location_id", "neighborhood_id", "neighbourhood_id",
            "zone_name", "neighborhood_name", "neighbourhood_name", "neighborhood", "name"]


def read(path):
    df = pd.read_csv(path, encoding="utf-8-sig")
    df.columns = df.columns.str.strip().str.lower()
    return df


def find(df, pattern):
    return next((c for c in df.columns if re.search(rf"(^|_)({pattern})($|_)", c)), None)


def with_coords(df):
    """Return df with numeric lat/lon columns, or None if it has no coordinates."""
    lat, lon = find(df, "lat|latitude"), find(df, "lon|lng|long|longitude")
    if not lat or not lon:
        return None
    df = df.assign(lat=pd.to_numeric(df[lat], errors="coerce"),
                   lon=pd.to_numeric(df[lon], errors="coerce"))
    return df.dropna(subset=["lat", "lon"])


def rgb(hex_color):
    return [int(hex_color[i:i + 2], 16) for i in (1, 3, 5)]


STOPS = [0, 75, 150, 250, 350, 450]  # middle of each AQI category
COLORS = np.array([rgb(c) for c in AQI_COLORS.values()])


def shade(values, alpha):
    channels = [np.interp(values, STOPS, COLORS[:, i]) for i in range(3)]
    return [[int(r), int(g), int(b), alpha] for r, g, b in zip(*channels)]


st.title("Pollution heatmap")
st.caption("Historical estimates, not live sensor readings or official health alerts.")

try:
    aqi = read(DATA / "historical_neighborhood_aqi.csv")
    zones = read(DATA / "neighborhoods.csv")
except (OSError, ValueError) as error:
    st.error(f"Could not read the map data: {error}")
    st.stop()

key = next((c for c in ID_NAMES if c in aqi.columns and c in zones.columns), None)
value = next((c for c in ("aqi", "estimated_aqi", "overall_aqi", "predicted_aqi") if c in aqi.columns), None)
when = next((c for c in ("timestamp", "datetime", "observation_time", "time", "date") if c in aqi.columns), None)
located = with_coords(zones)

if not key or not value or located is None:
    st.error("The column names are different from what this page expects.")
    st.code(f"historical_neighborhood_aqi.csv: {list(aqi.columns)}\nneighborhoods.csv: {list(zones.columns)}")
    st.stop()

aqi[value] = pd.to_numeric(aqi[value], errors="coerce")
aqi = aqi.dropna(subset=[value])
if when:
    counts = aqi.groupby(when)[key].nunique()
    times = sorted(counts.index, key=lambda t: str(pd.to_datetime(t, utc=True, errors="coerce")))
    full = [t for t in times if counts[t] == counts.max()]  # latest time with most zones
    chosen = st.selectbox("Snapshot time", times, index=times.index(full[-1]) if full else 0)
    aqi = aqi[aqi[when] == chosen]

points = aqi.drop_duplicates(key, keep="last")[[key, value]].astype({key: str})
located = located.astype({key: str}).drop_duplicates(key)
points = points.merge(located, on=key, suffixes=("", "_zone"))
if points.empty:
    st.warning("No neighbourhood has both an AQI value and coordinates for this time.")
    st.stop()

name = next((c for c in ("zone_name", "neighborhood_name", "neighbourhood_name", "name") if c in points.columns), key)
points["label"] = points[name].astype(str) + ": AQI " + points[value].round().astype(int).astype(str)
points["color"] = shade(points[value], 240)

c1, c2, c3, c4 = st.columns(4)
show_heat = c1.checkbox("Heat layer", True)
show_zones = c2.checkbox("Neighbourhood areas", True)
show_stations = c3.checkbox("Stations", True)
radius = c4.slider("Coverage (km)", 0.5, 5.0, 1.5, 0.5)

layers = []
km_lat = 111.0
km_lon = 111.0 * np.cos(np.radians(points["lat"].mean()))

if show_heat:  # inverse distance weighting over a grid, for display only
    pad_lat, pad_lon = radius / km_lat, radius / km_lon
    lats = np.linspace(points.lat.min() - pad_lat, points.lat.max() + pad_lat, 70)
    lons = np.linspace(points.lon.min() - pad_lon, points.lon.max() + pad_lon, 70)
    step_lat, step_lon = lats[1] - lats[0], lons[1] - lons[0]
    grid_lon, grid_lat = [g.ravel() for g in np.meshgrid(lons, lats)]
    dist = np.hypot((grid_lat[:, None] - points.lat.values) * km_lat,
                    (grid_lon[:, None] - points.lon.values) * km_lon)
    weight = 1 / np.maximum(dist, 0.05) ** 2
    values = (weight * points[value].values).sum(1) / weight.sum(1)
    near = dist.min(1) <= radius
    cells = [
        {"polygon": [[x, y], [x + step_lon, y], [x + step_lon, y + step_lat], [x, y + step_lat]],
         "color": color, "label": f"Estimated AQI {v:.0f}"}
        for x, y, v, color in zip(grid_lon[near] - step_lon / 2, grid_lat[near] - step_lat / 2,
                                  values[near], shade(values[near], 120))
    ]
    layers.append(pdk.Layer("PolygonLayer", cells, get_polygon="polygon", get_fill_color="color",
                            stroked=False, pickable=True))

boundary_file = DATA / "neighborhoods.geojson"
if show_zones and boundary_file.exists():
    layers.append(pdk.Layer("GeoJsonLayer", json.loads(boundary_file.read_text(encoding="utf-8-sig")),
                            filled=False, get_line_color=[31, 43, 48], line_width_min_pixels=2))

# Zone centres; drawn as rings to mark approximate areas when there is no boundary file
if show_zones:
    ring = not boundary_file.exists()
    layers.append(pdk.Layer("ScatterplotLayer", points[["lon", "lat", "label", "color"]],
                            get_position=["lon", "lat"], get_radius=500 if ring else 120,
                            filled=not ring, stroked=True, get_fill_color="color",
                            get_line_color=[31, 43, 48], line_width_min_pixels=2, pickable=not ring))

stations = None
for path in sorted(DATA.glob("*station*.csv")):
    try:
        stations = with_coords(read(path))
    except (OSError, ValueError):
        continue
    if stations is not None and not stations.empty:
        break

if show_stations and stations is not None and not stations.empty:
    title = next((c for c in ("station_name", "name", "station_id") if c in stations.columns), None)
    pins = stations.drop_duplicates(["lat", "lon"]).copy()
    pins["label"] = "Station: " + (pins[title].astype(str) if title else "monitor")
    layers.append(pdk.Layer("ScatterplotLayer", pins[["lon", "lat", "label"]],
                            get_position=["lon", "lat"], get_radius=90, radius_min_pixels=6,
                            get_fill_color=[31, 43, 48], get_line_color=[255, 255, 255],
                            stroked=True, line_width_min_pixels=2, pickable=True, auto_highlight=True))

st.pydeck_chart(pdk.Deck(
    layers=layers,
    initial_view_state=pdk.ViewState(latitude=points.lat.mean(), longitude=points.lon.mean(), zoom=12),
    map_style="light",
    tooltip={"text": "{label}"},
), height=560)

legend = " ".join(
    f'<span style="margin-right:18px;white-space:nowrap"><span style="color:{color}">●</span> {label}</span>'
    for label, color in AQI_COLORS.items()
)
st.markdown(legend, unsafe_allow_html=True)
if show_zones and not boundary_file.exists():
    st.caption("Rings are approximate areas, not real boundaries. Add data/neighborhoods.geojson for actual outlines.")
if show_stations and (stations is None or stations.empty):
    st.info("No station coordinates found. Add a CSV with 'station' in its name, latitude and longitude to the data folder.")
