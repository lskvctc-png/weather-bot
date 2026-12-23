import requests
from datetime import date, timedelta

CITIES = [
    {"name": "NYC (KLGA)", "lat": 40.7769, "lon": -73.8740, "unit": "fahrenheit", "tz": "America/New_York", "bucket": 2.0},
    {"name": "London (EGLL)", "lat": 51.4700, "lon": -0.4543, "unit": "celsius", "tz": "Europe/London", "bucket": 1.0},
    {"name": "Seoul (RKSI)", "lat": 37.4602, "lon": 126.4407, "unit": "celsius", "tz": "Asia/Seoul", "bucket": 1.0},
]

# 拉過去 30 日（避開未結算嘅今日／琴日，最穩陣）
end_date = date.today() - timedelta(days=2)
start_date = end_date - timedelta(days=29)

def fetch_json(url, params):
    r = requests.get(url, params=params, timeout=30)
    r.raise_for_status()
    return r.json()

print(f"Backtest period: {start_date} to {end_date}\n")
print(f"{'City':<15} | {'Days':>4} | {'MAE':>8} | {'Bias':>9} | {'Hit(±half)':>10}")
print("-" * 58)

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
    # 1. 實測/再分析基準（Archive API）
    actual = fetch_json("https://archive-api.open-meteo.com/v1/archive", common)
    # 2. 過去預報（Historical Forecast API）
    fc = fetch_json("https://historical-forecast-api.open-meteo.com/v1/forecast", common)

    a_map = dict(zip(actual["daily"]["time"], actual["daily"]["temperature_2m_max"]))
    f_map = dict(zip(fc["daily"]["time"], fc["daily"]["temperature_2m_max"]))

    diffs = []
    hits = 0
    for d, a_val in a_map.items():
        f_val = f_map.get(d)
        if a_val is None or f_val is None:
            continue
        diff = f_val - a_val  # 正數 = 預報偏高，負數 = 預報偏低
        diffs.append(diff)
        if abs(diff) <= c["bucket"] / 2.0:
            hits += 1

    n = len(diffs)
    if n == 0:
        print(f"{c['name']:<15} | {'0':>4} | {'N/A':>8} | {'N/A':>9} | {'N/A':>10}")
        continue

    mae = sum(abs(x) for x in diffs) / n
    bias = sum(diffs) / n
    hit_rate = (hits / n) * 100
    sym = "°F" if c["unit"] == "fahrenheit" else "°C"

    print(f"{c['name']:<15} | {n:>4} | {mae:>6.2f}{sym} | {bias:>+7.2f}{sym} | {hit_rate:>9.1f}%")
