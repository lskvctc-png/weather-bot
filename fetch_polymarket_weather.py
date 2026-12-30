import csv
import json
import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import requests

POLY_CSV = "polymarket_weather_log.csv"
FIELDNAMES = [
    "logged_at_utc",
    "city",
    "horizon",
    "target_date",
    "slug",
    "top_bucket",
    "top_price",
    "status",
]

CITIES = [
    {"city": "NYC (KLGA)", "slug_city": "nyc", "tz": "America/New_York"},
    {"city": "London (EGLC)", "slug_city": "london", "tz": "Europe/London"},
    {"city": "Seoul (RKSI)", "slug_city": "seoul", "tz": "Asia/Seoul"},
    {"city": "Tokyo (RJTT)", "slug_city": "tokyo", "tz": "Asia/Tokyo"},
    {"city": "Chicago (KORD)", "slug_city": "chicago", "tz": "America/Chicago"},
    {"city": "Paris (LFPG)", "slug_city": "paris", "tz": "Europe/Paris"},
]


def parse_list(val):
    if isinstance(val, list):
        return val
    if isinstance(val, str) and val.strip():
        try:
            parsed = json.loads(val)
            return parsed if isinstance(parsed, list) else []
        except Exception:
            return []
    return []


def fetch_event(slug):
    url = "https://gamma-api.polymarket.com/events"
    r = requests.get(url, params={"slug": slug}, timeout=20)
    r.raise_for_status()
    data = r.json()
    if isinstance(data, list) and data:
        return data[0]
    return None


def main():
    now_dt = datetime.now(timezone.utc)
    now_str = now_dt.strftime("%Y-%m-%d %H:%M:%S")
    file_exists = os.path.exists(POLY_CSV)

    rows_to_add = []
    for c in CITIES:
        local_today = now_dt.astimezone(ZoneInfo(c["tz"])).date()
        for idx, horizon in enumerate(["D0", "D1"]):
            target_dt = local_today + timedelta(days=idx)
            month_name = target_dt.strftime("%B").lower()
            slug = f"highest-temperature-in-{c['slug_city']}-on-{month_name}-{target_dt.day}-{target_dt.year}"
            target_date = target_dt.isoformat()

            try:
                ev = fetch_event(slug)
                markets = (ev or {}).get("markets") or []
                best_label, best_price = "", ""
                best_val = -1.0

                for m in markets:
                    outcomes = parse_list(m.get("outcomes"))
                    prices = parse_list(m.get("outcomePrices"))
                    label = m.get("groupItemTitle") or m.get("question") or (outcomes[0] if outcomes else "")
                    price_val = None
                    if prices:
                        try:
                            price_val = float(prices[0])
                        except Exception:
                            price_val = None
                    if price_val is not None and price_val > best_val:
                        best_val = price_val
                        best_label = str(label).strip()
                        best_price = f"{price_val:.3f}"

                if best_label and best_price:
                    rows_to_add.append({
                        "logged_at_utc": now_str,
                        "city": c["city"],
                        "horizon": horizon,
                        "target_date": target_date,
                        "slug": slug,
                        "top_bucket": best_label,
                        "top_price": best_price,
                        "status": "ok",
                    })
                    print(f"[PM OK] {c['city']} {horizon} {target_date}: {best_label} ({best_price})")
                else:
                    rows_to_add.append({
                        "logged_at_utc": now_str,
                        "city": c["city"],
                        "horizon": horizon,
                        "target_date": target_date,
                        "slug": slug,
                        "top_bucket": "",
                        "top_price": "",
                        "status": "not_found",
                    })
                    print(f"[PM MISS] {c['city']} {horizon} {target_date} ({slug})")
            except Exception as e:
                print(f"[PM ERR] {c['city']} {horizon} {target_date}: {e}")

    if rows_to_add:
        with open(POLY_CSV, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=FIELDNAMES)
            w.writeheader()
            w.writerows(rows_to_add)
if __name__ == "__main__":
    main()
