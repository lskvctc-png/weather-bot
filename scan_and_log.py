import csv
import os
import re
from datetime import datetime, timezone
import requests

WEATHER_CSV = "weather_log.csv"
POLY_CSV = "polymarket_weather_log.csv"
PAPER_CSV = "paper_trades.csv"

CITIES = [
    {"name": "NYC", "station": "KLGA", "lat": 40.7769, "lon": -73.8740, "unit": "fahrenheit", "tz": "America/New_York"},
    {"name": "London", "station": "EGLC", "lat": 51.5053, "lon": 0.0553, "unit": "celsius", "tz": "Europe/London"},
    {"name": "Seoul", "station": "RKSI", "lat": 37.4602, "lon": 126.4407, "unit": "celsius", "tz": "Asia/Seoul"},
    {"name": "Tokyo", "station": "RJTT", "lat": 35.5494, "lon": 139.7798, "unit": "celsius", "tz": "Asia/Tokyo"},
    {"name": "Chicago", "station": "KORD", "lat": 41.9742, "lon": -87.9073, "unit": "fahrenheit", "tz": "America/Chicago"},
    {"name": "Paris", "station": "LFPG", "lat": 49.0097, "lon": 2.5479, "unit": "celsius", "tz": "Europe/Paris"},
]

def fetch_models(city):
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": city["lat"],
        "longitude": city["lon"],
        "daily": "temperature_2m_max",
        "temperature_unit": city["unit"],
        "timezone": city["tz"],
        "forecast_days": 2,
        "models": "ecmwf_ifs025,icon_seamless",
    }
    r = requests.get(url, params=params, timeout=20)
    r.raise_for_status()
    d = r.json().get("daily", {})
    dates = d.get("time", [])
    ec = d.get("temperature_2m_max_ecmwf_ifs025", [])
    ic = d.get("temperature_2m_max_icon_seamless", [])
    out = []
    for i in range(min(len(dates), 2)):
        out.append({
            "horizon": f"D{i}",
            "target_date": dates[i],
            "ecmwf": ec[i] if i < len(ec) else None,
            "icon": ic[i] if i < len(ic) else None,
        })
    return out

def parse_bucket_center(label):
    nums = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", label or "")]
    if not nums:
        return None
    if len(nums) >= 2:
        return (nums[0] + nums[1]) / 2.0
    return nums[0]

def load_latest_poly():
    if not os.path.exists(POLY_CSV):
        return {}
    latest = {}
    with open(POLY_CSV, "r", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            clean_city = (row.get("city", "")).split("(")[0].strip()
            key = (clean_city, row.get("target_date", ""))
            raw_price = row.get("top_price") or row.get("price") or ""
            try:
                price = float(raw_price)
            except ValueError:
                continue
            label = row.get("top_bucket") or row.get("outcome") or row.get("bucket") or ""
            center = parse_bucket_center(label)
            if center is None:
                continue
            cur = latest.get(key)
            if cur is None or price >= cur["price"]:
                latest[key] = {"label": label, "center": center, "price": price}
    return latest

def existing_trade_keys():
    if not os.path.exists(PAPER_CSV):
        return set()
    keys = set()
    with open(PAPER_CSV, "r", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            keys.add((row.get("city", ""), row.get("target_date", ""), row.get("horizon", "")))
    return keys

def append_paper_trade(row):
    file_exists = os.path.exists(PAPER_CSV)
    fieldnames = [
        "logged_at_utc", "city", "target_date", "horizon",
        "ecmwf", "icon", "consensus", "pm_leader", "pm_price",
        "stake_usd", "status", "pnl_usd"
    ]
    with open(PAPER_CSV, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        if not file_exists:
            w.writeheader()
        w.writerow(row)

def main():
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    poly_map = load_latest_poly()
    seen = existing_trade_keys()
    print(f"[DIAG] loaded poly keys: {sorted(poly_map.keys())}")

    for c in CITIES:
        forecasts = fetch_models(c)
        print(f"[DIAG] {c['name']} forecasts count: {len(forecasts)}")
        for fc in forecasts:
            ec, ic = fc["ecmwf"], fc["icon"]
            if ec is None or ic is None:
                print(f"[SKIP] {c['name']} {fc['target_date']} missing model: ec={ec}, ic={ic}")
                continue
            spread = abs(ec - ic)
            threshold = 1.0
            consensus = (ec + ic) / 2.0
            key_pm = (c["name"], fc["target_date"])
            pm = poly_map.get(key_pm)
            if not pm:
                print(f"[SKIP] {c['name']} {fc['target_date']} no poly match (key={key_pm})")
                continue
            gap_buckets = abs(consensus - pm["center"])
            print(
                f"[CHECK] {c['name']} {fc['target_date']} ({fc['horizon']}) "
                f"ec={ec} ic={ic} spread={spread:.2f} consensus={consensus:.2f} "
                f"pm={pm['label']}@{pm['price']} center={pm['center']} gap={gap_buckets:.2f}"
            )
            if spread <= 2.5 and gap_buckets >= 0.5 and pm["price"] < 0.99:
                key = (c["name"], fc["target_date"], fc["horizon"])
                if key in seen:
                    print(f"[SKIP] already in paper_trades: {key}")
                    continue
                append_paper_trade({
                    "logged_at_utc": now_utc,
                    "city": c["name"],
                    "target_date": fc["target_date"],
                    "horizon": fc["horizon"],
                    "ecmwf": ec,
                    "icon": ic,
                    "consensus": round(consensus, 2),
                    "pm_leader": pm["label"],
                    "pm_price": pm["price"],
                    "stake_usd": 10.0,
                    "status": "PENDING",
                    "pnl_usd": "",
                })
                seen.add(key)
                print(f"[TRADE] appended: {key}")


if __name__ == "__main__":
    main()
