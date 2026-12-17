"""Run once from the Airpulse folder: python add_timelapse.py
Creates pages/Timelapse.py (time-lapse map of historical AQI). An existing copy goes to pages_backup/."""
import ast
import shutil
from pathlib import Path

root = Path(__file__).resolve().parent
pages = root / "pages"
if not (root / "APP.py").exists():
    raise SystemExit("Put add_timelapse.py next to APP.py and run it from there.")
pages.mkdir(exist_ok=True)

PAGE = r'''"""Time-lapse map: step through historical AQI hour by hour across Bengaluru."""
import re
import time

import pandas as pd
import pydeck as pdk
import streamlit as st

from alert_system import get_category
from modules.aqi_calculation import calculate_cpcb_aqi
from ui import AQI_COLORS, ROOT, apply_theme, loading

st.set_page_config(page_title="Timelapse · AirPulse", page_icon="🕒", layout="wide")

apply_theme(__file__)

# history column -> name expected by calculate_cpcb_aqi (CO left out: its unit varies)
POLLUTANTS = {"pm25": "PM2.5", "pm10": "PM10", "no2": "NO2", "so2": "SO2", "o3": "O3", "nh3": "NH3"}
PM25_BANDS = [(0, 30, 0, 50), (30, 60, 50, 100), (60, 90, 100, 200),
              (90, 120, 200, 300), (120, 250, 300, 400), (250, 500, 400, 500)]


def hex_rgb(value):
    value = value.lstrip("#")
    return [int(value[i:i + 2], 16) for i in (0, 2, 4)]


def pm25_only(value):
    """Fallback when fewer than 3 pollutants exist for an hour: PM2.5 sub-index."""
    for lo, hi, a, b in PM25_BANDS:
        if value <= hi:
            return a + (value - lo) * (b - a) / (hi - lo)
    return 500.0


def hour_aqi(row, columns):
    values = {POLLUTANTS[c]: float(row[c]) for c in columns if pd.notna(row[c])}
    try:
        aqi = calculate_cpcb_aqi(values).get("aqi")
    except Exception:
        aqi = None
    if aqi is None and pd.notna(row.get("pm25")):
        aqi = pm25_only(float(row["pm25"]))
    return aqi


def find_column(columns, pattern):
    for c in columns:
        if re.search(rf"(^|_)({pattern})($|_)", c.strip().lower()):
            return c
    return None


def parse_times(series):
    parsed = pd.to_datetime(series, utc=True, errors="coerce")
    serial = pd.to_numeric(series, errors="coerce")  # Excel serial dates
    fix = parsed.isna() & serial.notna()
    if fix.any():
        parsed.loc[fix] = pd.to_datetime(serial[fix], unit="D", origin="1899-12-30", utc=True)
    return parsed


@st.cache_data(show_spinner=False)
def load_frames(days):
    hist = pd.read_csv(ROOT / "data" / "neighborhood_history.csv",
                       encoding="utf-8-sig", sep=None, engine="python")
    hist.columns = hist.columns.astype(str).str.strip().str.lower()
    hist["time"] = parse_times(hist["timestamp"])
    hist = hist.dropna(subset=["time"])
    hist["location_id"] = hist["location_id"].astype(str).str.strip()
    hist = hist[hist["time"] >= hist["time"].max() - pd.Timedelta(days=days)]
    hist["hour"] = hist["time"].dt.floor("h")

    cols = [c for c in POLLUTANTS if c in hist.columns]
    for c in cols:
        hist[c] = pd.to_numeric(hist[c], errors="coerce").where(lambda s: s >= 0)
    hourly = hist.groupby(["location_id", "hour"], as_index=False)[cols].mean()
    hourly["aqi"] = hourly.apply(lambda r: hour_aqi(r, cols), axis=1)
    hourly = hourly.dropna(subset=["aqi"])

    places = pd.read_csv(ROOT / "data" / "neighborhoods.csv", encoding="utf-8-sig")
    id_col = find_column(places.columns, "location_id|zone_id|id")
    name_col = find_column(places.columns, "name")
    lat_col = find_column(places.columns, "lat|latitude")
    lon_col = find_column(places.columns, "lon|lng|long|longitude")
    if not (id_col and lat_col and lon_col):
        raise ValueError(f"Cannot find id/lat/lon columns in neighborhoods.csv: {list(places.columns)}")
    places = pd.DataFrame({
        "location_id": places[id_col].astype(str).str.strip(),
        "name": places[name_col] if name_col else places[id_col],
        "lat": pd.to_numeric(places[lat_col], errors="coerce"),
        "lon": pd.to_numeric(places[lon_col], errors="coerce"),
    }).dropna(subset=["lat", "lon"])

    data = hourly.merge(places, on="location_id", how="inner")
    data["aqi"] = data["aqi"].round().astype(int)
    data["category"] = data["aqi"].map(get_category)
    data["color"] = data["category"].map(lambda c: hex_rgb(AQI_COLORS[c]))
    data["label"] = data["aqi"].astype(str)
    data["hour_ist"] = data["hour"].dt.tz_convert("Asia/Kolkata")
    return data.sort_values("hour")


st.title("Time-lapse map")
st.caption("Drag the slider, or press Play, to watch hourly AQI change across Bengaluru's neighbourhoods.")

days = st.select_slider("History window (days)", options=[1, 2, 3, 7, 14, 30], value=7)

try:
    with loading("neighbourhood"):
        data = load_frames(days)
except (OSError, ValueError, KeyError) as error:
    st.error(f"Could not build the time-lapse: {error}")
    st.stop()

if data.empty:
    st.warning("No hourly AQI could be calculated from data/neighborhood_history.csv for this window.")
    st.stop()

hours = sorted(data["hour"].unique())
stamp = {h: pd.Timestamp(h).tz_convert("Asia/Kolkata").strftime("%d %b, %H:%M IST") for h in hours}

# Advance one step before the slider is created (Play mode)
if st.session_state.pop("_tl_advance", False):
    now = hours.index(st.session_state["tl_hour"]) if st.session_state.get("tl_hour") in hours else 0
    st.session_state["tl_hour"] = hours[(now + 1) % len(hours)]
if st.session_state.get("tl_hour") not in hours:
    st.session_state["tl_hour"] = hours[0]

left, right = st.columns([1, 3])
playing = left.toggle("Play", key="tl_play")
delay = left.select_slider("Speed", options=["Slow", "Medium", "Fast"], value="Medium")
chosen = right.select_slider("Hour", options=hours, key="tl_hour", format_func=lambda h: stamp[h])

frame = data[data["hour"] == chosen]
view = pdk.ViewState(latitude=float(data["lat"].mean()), longitude=float(data["lon"].mean()), zoom=10.6)
dots = pdk.Layer("ScatterplotLayer", data=frame, get_position="[lon, lat]", get_fill_color="color",
                 get_radius=1100, opacity=0.85, stroked=True, get_line_color=[255, 255, 255],
                 line_width_min_pixels=2, pickable=True)
text = pdk.Layer("TextLayer", data=frame, get_position="[lon, lat]", get_text="label", get_size=16,
                 get_color=[255, 255, 255], get_alignment_baseline="'center'")
st.pydeck_chart(pdk.Deck(layers=[dots, text], initial_view_state=view,
                         tooltip={"text": "{name}\nAQI {aqi} · {category}"}), height=520)

legend = "".join(
    f'<span style="display:inline-block;margin:0 14px 6px 0"><i style="display:inline-block;width:12px;'
    f'height:12px;border-radius:50%;background:{color};margin-right:6px"></i>{name}</span>'
    for name, color in AQI_COLORS.items())
st.markdown(legend, unsafe_allow_html=True)

a, b, c = st.columns(3)
worst = frame.loc[frame["aqi"].idxmax()]
a.metric("City average AQI", int(round(frame["aqi"].mean())))
b.metric("Worst neighbourhood", str(worst["name"]), f"AQI {int(worst['aqi'])}", delta_color="off")
c.metric("Neighbourhoods reporting", len(frame))

trend = data.groupby("hour_ist")["aqi"].mean().rename("Average AQI")
st.line_chart(trend)
st.caption("AQI uses the CPCB calculation from modules/aqi_calculation.py on hourly averages. "
           "Hours with fewer than 3 pollutants fall back to a PM2.5-only value.")

if playing:
    time.sleep({"Slow": 1.5, "Medium": 0.7, "Fast": 0.25}[delay])
    st.session_state["_tl_advance"] = True
    st.rerun()
'''

ast.parse(PAGE)  # stop if the page is not valid Python
target = pages / "Timelapse.py"
if target.exists():
    backup = root / "pages_backup"
    backup.mkdir(exist_ok=True)
    shutil.copy2(target, backup / target.name)
target.write_text(PAGE, encoding="utf-8")
print("Created", target.relative_to(root))
print("Restart Streamlit: streamlit run APP.py")
