import csv
import json
import os
import time
from datetime import datetime, timezone, timedelta
import requests

CSV_FILE = "weather_log.csv"
PM_CSV_FILE = "polymarket_weather_log.csv"
HKT = timezone(timedelta(hours=8))

# 先用 3 城做最穩陣嘅 1 日 4 次底盤；確認順之後再擴充其他站點
CITIES = [
    {
        "name": "NYC (KLGA)",
        "lat": 40.7769,
        "lon": -73.8740,
        "unit": "fahrenheit",
        "tz": "America/New_York",
        "pm_slug_city": "nyc",
    },
    {
        "name": "London (EGLC)",
        "lat": 51.5053,
        "lon": 0.0553,
        "unit": "celsius",
        "tz": "Europe/London",
        "pm_slug_city": "london",
    },
    {
        "name": "Seoul (RKSI)",
        "lat": 37.4602,
        "lon": 126.4407,
        "unit": "celsius",
        "tz": "Asia/Seoul",
        "pm_slug_city": "seoul",
    },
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


def _parse_list_field(val):
    if isinstance(val, list):
        return val
    if isinstance(val, str) and val.strip():
        try:
            parsed = json.loads(val)
            return parsed if isinstance(parsed, list) else []
        except Exception:
            return []
    return []


def _build_pm_slug(pm_slug_city: str, date_str: str) -> str:
    # date_str 格式: YYYY-MM-DD -> december-26-2026
    dt = datetime.strptime(date_str, "%Y-%m-%d")
    month = dt.strftime("%B").lower()
    day = dt.day  # 唔補零，例如 26、1、2
    year = dt.year
    return f"highest-temperature-in-{pm_slug_city}-on-{month}-{day}-{year}"


def fetch_polymarket_snapshot(city: dict, target_date: str):
    if not target_date:
        return "", "", "", "fail", "no_target_date"

    base_dt = datetime.strptime(target_date, "%Y-%m-%d")
    # 優先查當日；搵唔到就試聽日
    candidate_dates = [
        target_date,
        (base_dt + timedelta(days=1)).strftime("%Y-%m-%d"),
    ]

    last_err = "no_matching_event"
    for d in candidate_dates:
        slug = _build_pm_slug(city["pm_slug_city"], d)
        url = f"https://gamma-api.polymarket.com/events/slug/{slug}"
        try:
            resp = SESSION.get(url, timeout=15)
            if resp.status_code == 404:
                last_err = f"404:{slug}"
                continue
            resp.raise_for_status()
            ev = resp.json()
            if not isinstance(ev, dict) or not ev.get("markets"):
                last_err = "empty_markets"
                continue

            markets = ev.get("markets") or []
            parsed_items = []
            for m in markets:
                q = str(m.get("groupItemTitle") or m.get("question") or "").strip()
                outcomes = _parse_list_field(m.get("outcomes"))
                prices = _parse_list_field(m.get("outcomePrices"))
                yes_price = ""
                if outcomes and prices:
                    for o, p in zip(outcomes, prices):
                        if str(o).lower() == "yes":
                            yes_price = str(p)
                            break
                    if not yes_price:
                        yes_price = str(prices[0])
                try:
                    p_float = float(yes_price)
                    parsed_items.append((p_float, q))
                except Exception:
                    continue

            if not parsed_items:
                last_err = "no_prices"
                continue

            parsed_items.sort(key=lambda x: x[0], reverse=True)
            top_p, top_bucket = parsed_items[0]
            top3 = " | ".join([f"{q}:{p:.3f}" for p, q in parsed_items[:3]])
            return slug, top_bucket, f"{top_p:.3f} ({top3})", "ok", ""
        except requests.Timeout:
            last_err = "timeout"
        except requests.HTTPError as e:
            code = e.response.status_code if e.response is not None else "http"
            last_err = f"http_{code}"
        except Exception as e:
            last_err = type(e).__name__.lower()

    return "", "", "", "not_found", last_err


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


def ensure_pm_csv_header(path: str):
    expected_header = [
        "logged_at_hkt",
        "city",
        "target_date",
        "event_slug",
        "top_bucket",
        "top_price_and_top3",
        "status",
        "error",
    ]
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(expected_header)


def main():
    ensure_csv_header(CSV_FILE)
    ensure_pm_csv_header(PM_CSV_FILE)
    now_hkt = datetime.now(HKT).strftime("%Y-%m-%d %H:%M:%S")

    ok_count = 0
    fail_list = []

    with (
        open(CSV_FILE, "a", newline="", encoding="utf-8") as f_weather,
        open(PM_CSV_FILE, "a", newline="", encoding="utf-8") as f_pm,
    ):
        w_weather = csv.writer(f_weather)
        w_pm = csv.writer(f_pm)

        for idx, city in enumerate(CITIES):
            target_date, temp_max, status, err = fetch_forecast_max(city)
            unit_sym = "F" if city["unit"] == "fahrenheit" else "C"

            w_weather.writerow([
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

            slug, top_bucket, top_info, pm_status, pm_err = fetch_polymarket_snapshot(city, target_date)
            w_pm.writerow([
                now_hkt,
                city["name"],
                target_date,
                slug,
                top_bucket,
                top_info,
                pm_status,
                pm_err,
            ])
            print(f"[PM]   {city['name']} | {pm_status} | {slug or pm_err} | {top_bucket}")

            if idx < len(CITIES) - 1:
                time.sleep(2)

    total = len(CITIES)
    print(f"\nSummary @ {now_hkt} HKT: {ok_count}/{total} ok")
    if fail_list:
        print("Failed cities:", ", ".join(fail_list))


if __name__ == "__main__":
    main()
