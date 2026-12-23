import csv
import os
import time
from datetime import datetime, timezone, timedelta
import requests

CSV_FILE = "weather_log.csv"
HKT = timezone(timedelta(hours=8))

# 先用 3 城做最穩陣嘅 1 日 4 次底盤；確認順之後再擴充其他站點
CITIES = [
    {"name": "NYC (KLGA)",    "lat": 40.7769, "lon": -73.8740, "unit": "fahrenheit", "tz": "America/New_York"},
    {"name": "London (EGLC)", "lat": 51.5053, "lon":   0.0553, "unit": "celsius",    "tz": "Europe/London"},
    {"name": "Seoul (RKSI)",  "lat": 37.4602, "lon": 126.4407, "unit": "celsius",    "tz": "Asia/Seoul"},
]

SESSION = requests.Session()

def fetch_forecast_max(city: dict, retries: int = 3):
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": city["lat"],
        "longitude": city["lon"],
        "daily": "temperature_2m_max",
        "temperature_unit": city["unit"],
        "timezone": city["tz"],
        "forecast_days": 2,
    }
    last_err = ""
    for attempt in range(1, retries + 1):
        try:
            resp = SESSION.get(url, params=params, timeout=15)
            resp.raise_for_status()
            data = resp.json()
            dates = data["daily"]["time"]
            temps = data["daily"]["temperature_2m_max"]
            return dates[0], temps[0], "ok", ""
        except requests.Timeout:
            last_err = "timeout"
        except requests.HTTPError as e:
            code = e.response.status_code if e.response is not None else "http"
            last_err = f"http_{code}"
        except Exception as e:
            last_err = type(e).__name__.lower()

        if attempt < retries:
            time.sleep(2 * attempt)

    return "", "", "fail", last_err

def ensure_csv_header(path: str):
    expected_header = ["logged_at_hkt", "city", "target_date", "temp_max", "unit", "status", "error"]
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(expected_header)
        return

    with open(path, "r", newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))

    if not rows:
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(expected_header)
        return

    if rows[0] != expected_header:
        # 保留舊資料，補齊 status / error 欄，避免寫亂結構
        backup = path + ".bak"
        with open(backup, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerows(rows)

        new_rows = [expected_header]
        for r in rows[1:]:
            padded = (r + ["", "", ""])[:5] + ["legacy_ok", ""]
            new_rows.append(padded)
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerows(new_rows)

def main():
    ensure_csv_header(CSV_FILE)
    now_hkt = datetime.now(HKT).strftime("%Y-%m-%d %H:%M:%S")

    ok_count = 0
    fail_list = []

    with open(CSV_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)

        for idx, city in enumerate(CITIES):
            target_date, temp_max, status, err = fetch_forecast_max(city)
            unit_sym = "F" if city["unit"] == "fahrenheit" else "C"

            writer.writerow([
                now_hkt,
                city["name"],
                target_date,
                temp_max if status == "ok" else "",
                unit_sym,
                status,
                err,
            ])

            if status == "ok":
                ok_count += 1
                print(f"[OK]   {city['name']} | {target_date} | {temp_max}°{unit_sym}")
            else:
                fail_list.append(f"{city['name']}({err})")
                print(f"[FAIL] {city['name']} | {err}")

            if idx < len(CITIES) - 1:
                time.sleep(2)

    total = len(CITIES)
    print(f"\nSummary @ {now_hkt} HKT: {ok_count}/{total} ok")
    if fail_list:
        print("Failed cities:", ", ".join(fail_list))

if __name__ == "__main__":
    main()
