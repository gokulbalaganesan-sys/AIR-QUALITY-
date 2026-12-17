"""Run once from the Airpulse folder, AFTER add_locations.py: python scale_up.py
Prepares AirPulse for ~50+ neighbourhoods. Every file it changes is copied to scale_up_backup/ first."""
import ast
import shutil
from pathlib import Path

root = Path(__file__).resolve().parent
backup = root / "scale_up_backup"

# 1. Folders (only created if missing; nothing is moved or deleted)
for folder in ["data", "data_backup", "pages", "pages_backup", "modules"]:
    (root / folder).mkdir(exist_ok=True)
init = root / "modules" / "__init__.py"
if not init.exists():
    init.write_text("", encoding="utf-8")


def patch(path, edits, check_python=False, done_marker=None):
    """edits: list of (old, new). Skips the file if it is missing or already patched."""
    if not path.exists():
        print("Skipped (not found):", path.relative_to(root))
        return
    raw = path.read_bytes().decode("utf-8-sig")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    if done_marker and done_marker in text:
        print("Already done:", path.relative_to(root))
        return
    for old, new in edits:
        if old not in text:
            print(f"NOT CHANGED {path.name}: could not find this text:\n  {old[:70]!r}")
            return
        text = text.replace(old, new, 1)
    if check_python:
        ast.parse(text)
    backup.mkdir(exist_ok=True)
    shutil.copy2(path, backup / path.name)
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print("Patched:", path.relative_to(root))


# 2. alert_system.py: run alerts per neighbourhood so zones are never compared with each other
ALERTS_ADD = '''

def generate_alerts_by_location(forecast, **kwargs):
    """generate_alerts, run separately for every location_id (adds a location_id column)."""
    if "location_id" not in forecast.columns:
        return generate_alerts(forecast, **kwargs)
    parts = []
    for location_id, group in forecast.groupby("location_id"):
        alerts = generate_alerts(group, **kwargs)
        if not alerts.empty:
            alerts.insert(0, "location_id", location_id)
            parts.append(alerts)
    if not parts:
        return pd.DataFrame()
    return pd.concat(parts, ignore_index=True).sort_values("forecast_time").reset_index(drop=True)
'''
alerts = root / "alert_system.py"
if alerts.exists():
    text = alerts.read_bytes().decode("utf-8-sig")
    if "generate_alerts_by_location" not in text:
        crlf = "\r\n" in text
        new = text.rstrip() + "\n" + ALERTS_ADD
        ast.parse(new.replace("\r\n", "\n"))
        backup.mkdir(exist_ok=True)
        shutil.copy2(alerts, backup / alerts.name)
        alerts.write_bytes((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))
        print("Patched:", alerts.name)
    else:
        print("Already done:", alerts.name)

# 3. APP.py: search box so 50+ neighbourhood cards stay easy to use
patch(root / "APP.py", [
    ('<h2>Neighbourhood forecast AQI</h2><div class="grid" id="cards">',
     '<h2>Neighbourhood forecast AQI</h2>'
     '<input id="zf" placeholder="Search neighbourhoods" aria-label="Search neighbourhoods" '
     'style="width:100%;margin-bottom:14px;font:inherit;padding:10px;border-radius:12px;border:1px solid #CFD7D6">'
     '<div class="grid" id="cards">'),
    ("""setTimeout(()=>{const box=$('cards');box.innerHTML='';
if(!Z.length){box.innerHTML='<div class="glass">No readings yet. Run prediction.py to create data/forecast_aqi.csv.</div>';return}
Z.forEach(z=>{""",
     """function cards(f=''){const box=$('cards');box.innerHTML='';
if(!Z.length){box.innerHTML='<div class="glass">No readings yet. Run prediction.py to create data/forecast_aqi.csv.</div>';return}
const shown=Z.filter(z=>z.name.toLowerCase().includes(f.trim().toLowerCase()));
if(!shown.length){box.innerHTML='<div class="glass">No neighbourhood matches your search.</div>';return}
shown.forEach(z=>{"""),
    ("""b.onclick=()=>openZone(z);box.appendChild(b);b.querySelectorAll('[data-n]').forEach(count)});
toast('Forecast data loaded')},700);""",
     """b.onclick=()=>openZone(z);box.appendChild(b);b.querySelectorAll('[data-n]').forEach(count)})}
setTimeout(()=>{cards();toast('Forecast data loaded')},700);
$('zf').oninput=e=>cards(e.target.value);"""),
], check_python=True, done_marker='id="zf"')

# 4. pages/Timelapse.py: smaller dots so 50+ neighbourhoods do not overlap
patch(root / "pages" / "Timelapse.py", [
    ("get_radius=1100", "get_radius=420"),
    ("get_size=16", "get_size=11"),
], check_python=True, done_marker="get_radius=420")

print("\nNext: python prediction.py   (then restart: streamlit run APP.py)")
