import csv
import os
import re
from collections import defaultdict

WEATHER_CSV = "weather_log.csv"
PM_CSV = "polymarket_weather_log.csv"


def load_weather(path: str):
    rows = []
    if not os.path.exists(path):
        return rows
    with open(path, "r", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("status") != "ok":
                continue
            try:
                temp = float(r["temp_max"])
            except Exception:
                continue
            rows.append({
                "logged_at_hkt": r.get("logged_at_hkt", ""),
                "city": r.get("city", ""),
                "horizon": r.get("horizon", "D0"),
                "target_date": r.get("target_date", ""),
                "temp_max": temp,
                "unit": r.get("unit", ""),
            })
    return rows


def parse_top_price(info: str):
    if not info:
        return None
    m = re.match(r"^\s*([0-9]+(?:\.[0-9]+)?)", info)
    if not m:
        return None
    try:
        return float(m.group(1))
    except Exception:
        return None


def load_pm(path: str):
    rows = []
    if not os.path.exists(path):
        return rows
    with open(path, "r", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("status") != "ok":
                continue
            rows.append({
                "logged_at_hkt": r.get("logged_at_hkt", ""),
                "city": r.get("city", ""),
                "horizon": r.get("horizon", "D0"),
                "target_date": r.get("target_date", ""),
                "event_slug": r.get("event_slug", ""),
                "top_bucket": r.get("top_bucket", ""),
                "top_price": parse_top_price(r.get("top_price_and_top3", "")),
                "raw_top3": r.get("top_price_and_top3", ""),
            })
    return rows


def main():
    w_rows = load_weather(WEATHER_CSV)
    pm_rows = load_pm(PM_CSV)

    # 以 (city, horizon, target_date) 拎最新一筆對齊
    w_latest = {}
    for r in w_rows:
        key = (r["city"], r["horizon"], r["target_date"])
        w_latest[key] = r

    pm_latest = {}
    for r in pm_rows:
        key = (r["city"], r["horizon"], r["target_date"])
        pm_latest[key] = r

    all_keys = sorted(set(w_latest.keys()) | set(pm_latest.keys()))
    print("=== 最新 D0 / D1 對數快照 ===")
    for k in all_keys:
        city, horizon, target_date = k
        w = w_latest.get(k)
        pm = pm_latest.get(k)
        w_str = f"{w['temp_max']}°{w['unit']}" if w else "N/A"
        if pm:
            p_str = f"{pm['top_price']:.3f}" if pm["top_price"] is not None else "N/A"
            pm_str = f"{pm['top_bucket']} ({p_str})"
        else:
            pm_str = "N/A"
        flag = ""
        if pm and pm["top_price"] is not None and pm["top_price"] < 0.70:
            flag = "  <-- 高分歧/有水位"
        print(f"{city:14s} | {horizon:9s} | {target_date} | OM: {w_str:8s} | PM: {pm_str}{flag}")

    # 檢查同一日 D1 -> D0 預報跳動
    by_city_date = defaultdict(dict)
    for (city, horizon, target_date), r in w_latest.items():
        if horizon in ("D0", "D1"):
            by_city_date[(city, target_date)][horizon] = r["temp_max"]

    print("\n=== 同日 D1 -> D0 預報跳動 ===")
    found_shift = False
    for (city, target_date), d in sorted(by_city_date.items()):
        if "D0" in d and "D1" in d:
            found_shift = True
            diff = d["D0"] - d["D1"]
            print(f"{city:14s} | {target_date} | D1={d['D1']} -> D0={d['D0']} (diff={diff:+.2f})")
    if not found_shift:
        print("暫時未有同一日同時齊 D1 同 D0 嘅紀錄（等排程跑多一兩日就會出）。")


if __name__ == "__main__":
    main()
