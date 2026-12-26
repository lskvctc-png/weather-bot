import requests

CITIES = [
    {
        "name": "NYC (KLGA)",
        "lat": 40.7769,
        "lon": -73.8740,
        "unit": "fahrenheit",
        "tz": "America/New_York",
        "local_model": "gfs_seamless",
    },
    {
        "name": "London (EGLC)",
        "lat": 51.5053,
        "lon": 0.0553,
        "unit": "celsius",
        "tz": "Europe/London",
        "local_model": "ukmo_seamless",
    },
    {
        "name": "Seoul (RKSI)",
        "lat": 37.4602,
        "lon": 126.4407,
        "unit": "celsius",
        "tz": "Asia/Seoul",
        "local_model": "kma_seamless",
    },
]

EXTRA_MODEL = "icon_seamless"

for c in CITIES:
    url = "https://api.open-meteo.com/v1/forecast"
    models = f"best_match,ecmwf_ifs025,{EXTRA_MODEL},{c['local_model']}"
    params = {
        "latitude": c["lat"],
        "longitude": c["lon"],
        "daily": "temperature_2m_max",
        "temperature_unit": c["unit"],
        "timezone": c["tz"],
        "forecast_days": 2,
        "models": models,
    }
    resp = requests.get(url, params=params, timeout=15)
    resp.raise_for_status()
    d = resp.json().get("daily", {})
    unit_sym = "F" if c["unit"] == "fahrenheit" else "C"

    print(f"\n=== {c['name']} ===")
    for i, day in enumerate(["D0", "D1"]):
        t_date = d.get("time", ["", ""])[i]
        bm = d.get("temperature_2m_max_best_match", [None, None])[i]
        ec = d.get("temperature_2m_max_ecmwf_ifs025", [None, None])[i]
        ic = d.get(f"temperature_2m_max_{EXTRA_MODEL}", [None, None])[i]
        loc = d.get(f"temperature_2m_max_{c['local_model']}", [None, None])[i]
        print(
            f"  {day} ({t_date}) | default: {bm}°{unit_sym}"
            f" | ECMWF: {ec}°{unit_sym}"
            f" | ICON: {ic}°{unit_sym}"
            f" | {c['local_model']}: {loc}°{unit_sym}"
        )
