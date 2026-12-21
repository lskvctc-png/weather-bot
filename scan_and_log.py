import csv
from datetime import datetime
from pathlib import Path
import requests

url = (
    "https://api.open-meteo.com/v1/forecast"
    "?latitude=22.3193&longitude=114.1694"
    "&daily=temperature_2m_max,temperature_2m_min"
    "&timezone=Asia/Hong_Kong"
)
data = requests.get(url, timeout=15).json()
dates = data["daily"]["time"]
max_t = data["daily"]["temperature_2m_max"]
min_t = data["daily"]["temperature_2m_min"]

run_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
log_path = Path(__file__).resolve().parent / "weather_log.csv"
write_header = not log_path.exists()

with log_path.open("a", newline="", encoding="utf-8-sig") as f:
    writer = csv.writer(f)
    if write_header:
        writer.writerow(["run_at", "target_date", "min_c", "max_c"])
    for d, hi, lo in zip(dates, max_t, min_t):
        writer.writerow([run_at, d, lo, hi])

print(f"已寫入 {len(dates)} 筆記錄 -> {log_path}")