
"""Run from the Airpulse folder: python add_locations.py"""
import csv
import math
import re
import shutil
from pathlib import Path

PATH = Path(__file__).resolve().parent / "data" / "neighborhoods.csv"

# (name, latitude, longitude). Approximate Bengaluru centres: check each on Google Maps and
# correct any that look off, then run this once. Use None to get a placeholder point.
NEW = [
    ("Indiranagar", 12.9784, 77.6408),
    ("Koramangala", 12.9352, 77.6245),
    ("HSR Layout", 12.9116, 77.6389),
    ("BTM Layout", 12.9166, 77.6101),
    ("Jayanagar", 12.9308, 77.5838),
    ("JP Nagar", 12.9063, 77.5857),
    ("Basavanagudi", 12.9422, 77.5738),
    ("Malleshwaram", 13.0035, 77.5648),
    ("Rajajinagar", 12.9911, 77.5524),
    ("Yeshwanthpur", 13.0285, 77.5409),
    ("Hebbal", 13.0358, 77.5970),
    ("Yelahanka", 13.1007, 77.5963),
    ("RT Nagar", 13.0210, 77.5950),
    ("Sadashivanagar", 13.0068, 77.5798),
    ("Vijayanagar", 12.9719, 77.5300),
    ("Banashankari", 12.9255, 77.5468),
    ("Kengeri", 12.9174, 77.4833),
    ("Electronic City", 12.8452, 77.6602),
    ("Bommanahalli", 12.9081, 77.6238),
    ("Whitefield", 12.9698, 77.7500),
    ("Marathahalli", 12.9569, 77.7011),
    ("Bellandur", 12.9304, 77.6784),
    ("Mahadevapura", 12.9910, 77.6970),
    ("KR Puram", 13.0068, 77.6955),
    ("Domlur", 12.9610, 77.6387),
    ("Ulsoor", 12.9816, 77.6199),
    ("Shivajinagar", 12.9857, 77.6057),
    ("MG Road", 12.9756, 77.6068),
    ("Richmond Town", 12.9618, 77.6006),
    ("Lalbagh", 12.9507, 77.5848),
    ("Wilson Garden", 12.9475, 77.5970),
    ("Majestic", 12.9767, 77.5713),
    ("Frazer Town", 12.9985, 77.6130),
    ("Banaswadi", 13.0140, 77.6510),
    ("Kalyan Nagar", 13.0250, 77.6400),
    ("HBR Layout", 13.0348, 77.6190),
    ("Peenya", 13.0285, 77.5197),
    ("Jalahalli", 13.0450, 77.5400),
    ("Mathikere", 13.0300, 77.5650),
    ("Sanjay Nagar", 13.0378, 77.5760),
    ("Vidyaranyapura", 13.0780, 77.5580),
    ("Nagarbhavi", 12.9600, 77.5100),
    ("Rajarajeshwari Nagar", 12.9270, 77.5190),
    ("Uttarahalli", 12.9020, 77.5430),
    ("Bannerghatta Road", 12.8950, 77.5990),
    ("Hoodi", 12.9920, 77.7160),
    ("Brookefield", 12.9650, 77.7170),
    ("Varthur", 12.9390, 77.7410),
    ("CV Raman Nagar", 12.9854, 77.6640),
    ("Murugeshpalya", 12.9600, 77.6600),
    ("Ejipura", 12.9440, 77.6290),
    ("Adugodi", 12.9440, 77.6070),
    ("Hennur", 13.0380, 77.6350),
    ("Cooke Town", 13.0010, 77.6240),
    ("Vasanth Nagar", 12.9915, 77.5880),
    ("Basaveshwara Nagar", 12.9890, 77.5380),
    ("Kodigehalli", 13.0630, 77.5900),
    ("Thanisandra", 13.0600, 77.6290),
    ("Hulimavu", 12.8800, 77.6050),
]
MIN_KM = 0.6  # skip a place if an existing zone is already this close (catches renamed duplicates)
LIMIT = 50  # stop after this many new rows (names already in the file are skipped)

with PATH.open(encoding="utf-8-sig", newline="") as f:
    reader = csv.DictReader(f)
    columns, rows = reader.fieldnames, list(reader)


def km(a, b, c, d):
    p = math.pi / 180
    h = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def column(pattern):
    found = [c for c in columns if re.search(rf"(^|_)({pattern})($|_)", c.strip().lower())]
    return found[0] if found else None


lat, lon = column("lat|latitude"), column("lon|lng|long|longitude")
name = column("name")
ident = column("id")
if not (rows and lat and lon and name):
    raise SystemExit(f"Unexpected columns, nothing changed: {columns}")

centre_lat = sum(float(r[lat]) for r in rows) / len(rows)
centre_lon = sum(float(r[lon]) for r in rows) / len(rows)
# Columns with the same value in every row (such as a city) are copied.
shared = {c: rows[0][c] for c in columns if len({r[c] for r in rows}) == 1}
existing = {r[name].strip().lower() for r in rows}
added = []

for i, (title, y, x) in enumerate(NEW):
    if len(added) >= LIMIT:
        break
    if title.lower() in existing:
        continue
    if y is not None:
        near = [r[name] for r in rows if km(y, x, float(r[lat]), float(r[lon])) < MIN_KM]
        if near:
            print(f"Skipped {title}: same spot as existing zone '{near[0]}'")
            continue
    if y is not None and not (12.7 <= y <= 13.3 and 77.3 <= x <= 77.9):
        raise SystemExit(f"{title}: coordinates are outside Bengaluru. Nothing changed.")
    angle = math.radians(72 * i)
    if y is None or x is None:
        y = centre_lat + 1.2 * math.cos(angle) / 111
        x = centre_lon + 1.2 * math.sin(angle) / (111 * math.cos(math.radians(centre_lat)))
    row = {c: shared.get(c, "") for c in columns}
    row.update({name: title, lat: f"{y:.6f}", lon: f"{x:.6f}"})
    if ident and ident != name:
        match = re.match(r"(.*?)(\d+)$", rows[-1][ident].strip())
        if not match:
            raise SystemExit(f"Cannot continue the ID pattern '{rows[-1][ident]}'. Nothing changed.")
        prefix, number = match.groups()
        row[ident] = f"{prefix}{int(number) + 1:0{len(number)}d}"
    rows.append(row)
    added.append(row)

if not added:
    raise SystemExit("These locations are already in the file.")

backup = PATH.parent.parent / "data_backup"
backup.mkdir(exist_ok=True)
if not (backup / PATH.name).exists():
    shutil.copy2(PATH, backup / PATH.name)

with PATH.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=columns)
    writer.writeheader()
    writer.writerows(rows)

print(f"Added {len(added)} locations. Total: {len(rows)}")
for row in added:
    print(row)
