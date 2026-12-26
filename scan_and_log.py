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


def fetch_forecast_2days(city: dict, retries: int = 3):
    """一次過攞當地 D0 (今日) 同 D1 (聽日) 最高溫預報"""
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
            results = []
            for i, horizon in enumerate(["D0", "D1"]):
                if i < len(dates) and i < len(temps):
                    results.append((horizon, dates[i], temps[i], "ok", ""))
                else:
                    results.append((horizon, "", "", "fail", "missing_day"))
            return results
        except requests.Timeout:
            last_err = "timeout"
        except requests.HTTPError as e:
            code = e.response.status_code if e.response is not None else "http"
            last_err = f"http_{code}"
        except Exception as e:
            last_err = type(e).__name__.lower()

        if attempt < retries:
            time.sleep(2 * attempt)

    return [
        ("D0", "", "", "fail", last_err),
        ("D1", "", "", "fail", last_err),
    ]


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
    day = dt.day  # 唔補零
    year = dt.year
    return f"highest-temperature-in-{pm_slug_city}-on-{month}-{day}-{year}"


def fetch_polymarket_by_date(city: dict, target_date: str):
    """精準查詢指定日期嘅 Polymarket 最高溫盤口"""
    if not target_date:
        return "", "", "", "fail", "no_target_date"

    slug = _build_pm_slug(city["pm_slug_city"], target_date)
    url = f"https://gamma-api.polymarket.com/events/slug/{slug}"
    try:
        resp = SESSION.get(url, timeout=15)
        if resp.status_code == 404:
            return slug, "", "", "not_found", f"404:{slug}"
        resp.raise_for_status()
        ev = resp.json()
        if not isinstance(ev, dict) or not ev.get("markets"):
            return slug, "", "", "not_found", "empty_markets"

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
            return slug, "", "", "not_found", "no_prices"

        parsed_items.sort(key=lambda x: x[0], reverse=True)
        top_p, top_bucket = parsed_items[0]
        top3 = " | ".join([f"{q}:{p:.3f}" for p, q in parsed_items[:3]])
        return slug, top_bucket, f"{top_p:.3f} ({top3})", "ok", ""
    except requests.Timeout:
        return slug, "", "", "fail", "timeout"
    except requests.HTTPError as e:
        code = e.response.status_code if e.response is not None else "http"
        return slug, "", "", "fail", f"http_{code}"
    except Exception as e:
        return slug, "", "", "fail", type(e).__name__.lower()


def ensure_weather_csv_header(path: str):
    expected_header = ["logged_at_hkt", "city", "horizon", "target_date", "temp_max", "unit", "status", "error"]
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        with open(path, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(expected_header)
        return

    with open(path, "r", newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))

    if not rows:
        with open(path, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(expected_header)
        return

    if rows[0] != expected_header:
        old_header = rows[0]
        backup = path + ".bak"
        with open(backup, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows(rows)

        new_rows = [expected_header]
        if old_header == ["logged_at_hkt", "city", "target_date", "temp_max", "unit", "status", "error"]:
            for r in rows[1:]:
                r_pad = (r + [""] * 7)[:7]
                new_rows.append([r_pad[0], r_pad[1], "legacy_D0", r_pad[2], r_pad[3], r_pad[4], r_pad[5], r_pad[6]])
        else:
            for r in rows[1:]:
                r_pad = (r + [""] * 8)[:8]
                new_rows.append(r_pad)

        with open(path, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows(new_rows)


def ensure_pm_csv_header(path: str):
    expected_header = [
        "logged_at_hkt",
        "city",
        "horizon",
        "target_date",
        "event_slug",
        "top_bucket",
        "top_price_and_top3",
        "status",
        "error",
    ]
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        with open(path, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(expected_header)
        return

    with open(path, "r", newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))

    if not rows:
        with open(path, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(expected_header)
        return

    if rows[0] != expected_header:
        old_header = rows[0]
        backup = path + ".bak"
        with open(backup, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows(rows)

        new_rows = [expected_header]
        if old_header == [
            "logged_at_hkt",
            "city",
            "target_date",
            "event_slug",
            "top_bucket",
            "top_price_and_top3",
            "status",
            "error",
        ]:
            for r in rows[1:]:
                r_pad = (r + [""] * 8)[:8]
                new_rows.append([r_pad[0], r_pad[1], "legacy_D0", r_pad[2], r_pad[3], r_pad[4], r_pad[5], r_pad[6], r_pad[7]])
        else:
            for r in rows[1:]:
                r_pad = (r + [""] * 9)[:9]
                new_rows.append(r_pad)

        with open(path, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows(new_rows)


def main():
    ensure_weather_csv_header(CSV_FILE)
    ensure_pm_csv_header(PM_CSV_FILE)
    now_hkt = datetime.now(HKT).strftime("%Y-%m-%d %H:%M:%S")

    w_ok = 0
    pm_ok = 0
    total_rows = 0

    with (
        open(CSV_FILE, "a", newline="", encoding="utf-8") as f_weather,
        open(PM_CSV_FILE, "a", newline="", encoding="utf-8") as f_pm,
    ):
        w_weather = csv.writer(f_weather)
        w_pm = csv.writer(f_pm)

        for idx, city in enumerate(CITIES):
            day_forecasts = fetch_forecast_2days(city)
            unit_sym = "F" if city["unit"] == "fahrenheit" else "C"

            for horizon, target_date, temp_max, status, err in day_forecasts:
                total_rows += 1
                w_weather.writerow([
                    now_hkt,
                    city["name"],
                    horizon,
                    target_date,
                    temp_max if status == "ok" else "",
                    unit_sym,
                    status,
                    err,
                ])
                if status == "ok":
                    w_ok += 1
                    print(f"[W OK]   {city['name']} | {horizon} | {target_date} | {temp_max}°{unit_sym}")
                else:
                    print(f"[W FAIL] {city['name']} | {horizon} | {err}")

                slug, top_bucket, top_info, pm_status, pm_err = fetch_polymarket_by_date(city, target_date)
                w_pm.writerow([
                    now_hkt,
                    city["name"],
                    horizon,
                    target_date,
                    slug,
                    top_bucket,
                    top_info,
                    pm_status,
                    pm_err,
                ])
                if pm_status == "ok":
                    pm_ok += 1
                print(f"[PM]     {city['name']} | {horizon} | {target_date} | {pm_status} | {top_bucket or pm_err}")

                time.sleep(0.5)

            if idx < len(CITIES) - 1:
                time.sleep(1.5)

    print(f"\nSummary @ {now_hkt} HKT: Weather {w_ok}/{total_rows} ok | Polymarket {pm_ok}/{total_rows} ok")


if __name__ == "__main__":
    main()
