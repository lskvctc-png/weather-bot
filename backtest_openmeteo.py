import time
import requests
from datetime import date, timedelta

# 改呢度揀邊批：1 = 前 4 個，2 = 後 4 個
BATCH = 1

ALL_CITIES = [
    # Batch 1
    {"name": "NYC (KLGA)",      "lat": 40.7769, "lon": -73.8740, "unit": "fahrenheit", "tz": "America/New_York",    "bucket": 2.0},
    {"name": "London (EGLC)",   "lat": 51.5053, "lon":   0.0553, "unit": "celsius",    "tz": "Europe/London",       "bucket": 1.0},
    {"name": "Seoul (RKSI)",    "lat": 37.4602, "lon": 126.4407, "unit": "celsius",    "tz": "Asia/Seoul",          "bucket": 1.0},
    {"name": "Chicago (KORD)",  "lat": 41.9742, "lon": -87.9073, "unit": "fahrenheit", "tz": "America/Chicago",     "bucket": 2.0},
    # Batch 2
    {"name": "LA (KLAX)",       "lat": 33.9416, "lon":-118.4085, "unit": "fahrenheit", "tz": "America/Los_Angeles", "bucket": 2.0},
    {"name": "Paris (LFPB)",    "lat": 48.9694, "lon":   2.4414, "unit": "celsius",    "tz": "Europe/Paris",        "bucket": 1.0},
    {"name": "Tokyo (RJTT)",    "lat": 35.5494, "lon": 139.7798, "unit": "celsius",    "tz": "Asia/Tokyo",          "bucket": 1.0},
    {"name": "Shanghai (ZSPD)", "lat": 31.1443, "lon": 121.8083, "unit": "celsius",    "tz": "Asia/Shanghai",       "bucket": 1.0},
]

CITIES = ALL_CITIES[:4] if BATCH == 1 else ALL_CITIES[4:]

end_date = date.today() - timedelta(days=2)
start_date = end_date - timedelta(days=29)

def fetch_json(url, params, retries=2):
    for attempt in range(1, retries + 1):
        try:
            r = requests.get(url, params=params, timeout=15)
            r.raise_for_status()
            return r.json()
        except Exception:
            if attempt == retries:
                raise
            time.sleep(2)

print(f"Batch {BATCH} | Period: {start_date} to {end_date}\n")
print(f"{'City':<16} | {'Days':>4} | {'MAE':>8} | {'Bias':>9} | {'Hit(±half)':>10}")
print("-" * 60)

for c in CITIES:
    common = {
        "latitude": c["lat"],
        "longitude": c["lon"],
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "daily": "temperature_2m_max",
        "temperature_unit": c["unit"],
        "timezone": c["tz"],
    }
    try:
        actual = fetch_json("https://archive-api.open-meteo.com/v1/archive", common)
        time.sleep(1)
        fc = fetch_json("https://historical-forecast-api.open-meteo.com/v1/forecast", common)
    except Exception as e:
        print(f"{c['name']:<16} | {'ERR':>4} | {str(e)[:28]}")
        continue

    a_map = dict(zip(actual["daily"]["time"], actual["daily"]["temperature_2m_max"]))
    f_map = dict(zip(fc["daily"]["time"], fc["daily"]["temperature_2m_max"]))

    diffs = []
    hits = 0
    for d, a_val in a_map.items():
        f_val = f_map.get(d)
        if a_val is None or f_val is None:
            continue
        diff = f_val - a_val
        diffs.append(diff)
        if abs(diff) <= c["bucket"] / 2.0:
            hits += 1

    n = len(diffs)
    if n == 0:
        print(f"{c['name']:<16} | {'0':>4} | {'N/A':>8} | {'N/A':>9} | {'N/A':>10}")
    else:
        mae = sum(abs(x) for x in diffs) / n
        bias = sum(diffs) / n
        hit_rate = (hits / n) * 100
        sym = "°F" if c["unit"] == "fahrenheit" else "°C"
        print(f"{c['name']:<16} | {n:>4} | {mae:>6.2f}{sym} | {bias:>+7.2f}{sym} | {hit_rate:>9.1f}%")

    time.sleep(1)
