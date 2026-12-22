"""Weather from Open-Meteo.com: free for apps without ads or payment, no key or account, and it must
be credited (CC BY 4.0). This is the only code that uses the internet. It sends the name being
searched for, or the position of the chosen city, and nothing else. This computer's own location is
never read. The same as Weather.kt in the Android app."""
from __future__ import annotations

import json
import time

import engine

SITE = "https://open-meteo.com/"
PATH = engine.DATA_DIR / "weather.json"
TOO_OLD = 6 * 3600


def _get(url: str) -> dict:
    from urllib.request import Request, urlopen
    with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=10) as r:
        return json.load(r)


def search(name: str) -> list[dict]:
    """Cities with this name: name, place (with region and country), lat and lon."""
    from urllib.parse import quote
    found = _get("https://geocoding-api.open-meteo.com/v1/search?count=6&language=en&name=" + quote(name.strip()))
    out = []
    for c in found.get("results") or []:
        parts = list(dict.fromkeys(p for p in (c.get("name"), c.get("admin1"), c.get("country")) if p))
        out.append({"name": c["name"], "place": ", ".join(parts), "lat": c["latitude"], "lon": c["longitude"]})
    return out


def refresh(city: dict) -> dict:
    """Ask for the weather now and keep it. Raises OSError if it can't be reached."""
    at = f"latitude={city['lat']:.2f}&longitude={city['lon']:.2f}"
    c = _get(f"https://api.open-meteo.com/v1/forecast?{at}&current=temperature_2m,weather_code,is_day")["current"]
    now = {"celsius": c["temperature_2m"], "code": c["weather_code"], "day": c["is_day"] == 1,
           "at": time.time(), "place": city["place"]}
    engine._write_json(PATH, now)
    return now


def latest(city: dict | None) -> dict | None:
    """The last weather for this city, unless it is too old to show."""
    now = engine._read_json(PATH, None)
    if not city or not now or now.get("place") != city["place"] or not -60 <= time.time() - now["at"] <= TOO_OLD:
        return None
    return now


def sky(code: int, day: bool) -> tuple[str, str]:
    """Words and icon for a WMO weather code."""
    for codes, words, name in (
            ((0,), "Clear", "sun" if day else "moon"), ((1,), "Mostly clear", "sun" if day else "moon"),
            ((2,), "Partly cloudy", "cloud_sun" if day else "cloud_moon"), ((3,), "Cloudy", "cloud"),
            ((45, 48), "Fog", "fog"), (range(51, 58), "Drizzle", "rain"), (range(61, 68), "Rain", "rain"),
            ((*range(71, 78), 85, 86), "Snow", "snow"), (range(80, 83), "Showers", "rain"),
            (range(95, 100), "Thunderstorm", "storm")):
        if code in codes:
            return words, name
    return "Weather", "cloud"
