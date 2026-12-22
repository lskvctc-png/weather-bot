import csv
from collections import defaultdict

rows_by_date = defaultdict(list)
with open("weather_log.csv", newline="", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        rows_by_date[r["target_date"]].append(r)

min_diffs = []
max_diffs = []

print("target_date | runs | min_range(°C) | max_range(°C)")
for d in sorted(rows_by_date):
    recs = rows_by_date[d]
    if len(recs) < 2:
        continue
    mins = [float(x["min_c"]) for x in recs]
    maxs = [float(x["max_c"]) for x in recs]
    min_span = max(mins) - min(mins)
    max_span = max(maxs) - min(maxs)
    min_diffs.append(min_span)
    max_diffs.append(max_span)
    print(f"{d}  | {len(recs):4d} | {min_span:13.2f} | {max_span:13.2f}")

if min_diffs:
    print(f"\nAvg min_c spread: {sum(min_diffs)/len(min_diffs):.2f}°C")
    print(f"Avg max_c spread: {sum(max_diffs)/len(max_diffs):.2f}°C")
else:
    print("暫時未有足夠重複 target_date 做對比。")
