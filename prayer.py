"""Prayer times, worked out on this computer from the position of the chosen city. Nothing is sent
or looked up. The same as Prayer.kt in the Android app: change both together.

The sun's position is from the U.S. Naval Observatory's short formula, good to a few seconds for this.
Mosques add their own minutes and may use another method, so a time can differ from the local one.
"""
from __future__ import annotations

import datetime as dt
from math import acos, asin, atan, atan2, cos, degrees, floor, radians, sin, tan

NAMES = ("Fajr", "Dhuhr", "Asr", "Maghrib", "Isha")
# angle of the sun below the horizon at Fajr and at Isha, or minutes after Maghrib for Isha
METHODS = {"karachi": (18, 18, 0), "mwl": (18, 17, 0), "makkah": (18.5, 0, 90), "isna": (15, 15, 0), "egypt": (19.5, 17.5, 0)}
METHOD_NAMES = {"karachi": "Karachi", "mwl": "World League", "makkah": "Makkah", "isna": "N. America", "egypt": "Egypt"}
CARE = 3  # minutes kept at both ends of a fast, for hills, tall buildings and the far side of a city
UTC = dt.timezone.utc


def _sun(days: float) -> tuple[float, float]:
    """Declination in degrees and equation of time in hours, so many days after noon UTC on 1 January 2000."""
    g = radians(357.529 + 0.98560028 * days)
    q = 280.459 + 0.98564736 * days
    long = radians(q + 1.915 * sin(g) + 0.020 * sin(2 * g))
    tilt = radians(23.439 - 0.00000036 * days)
    rise = degrees(atan2(cos(tilt) * sin(long), cos(long))) / 15
    late = q / 15 - rise
    return degrees(asin(sin(tilt) * sin(long))), late - 24 * floor(late / 24 + 0.5)


def times(day: dt.date, lat: float, lon: float, method="karachi", hanafi=True) -> dict[str, dt.datetime] | None:
    """Fajr, Sunrise, Dhuhr, Asr, Maghrib and Isha of this day in the city, in UTC, to the minute.
    None where the sun doesn't rise or set that day."""
    fajr, isha, after = METHODS.get(method, METHODS["karachi"])
    start = (day - dt.date(2000, 1, 1)).days - 0.5  # midnight UTC of this day

    def noon(guess):
        return 12 - lon / 15 - _sun(start + guess / 24)[1]

    def at(angle, side, guess):
        """When the sun is this far below the horizon (negative: above it), before or after noon."""
        for _ in range(3):
            sun = radians(_sun(start + guess / 24)[0])
            below = radians(angle(degrees(sun)) if callable(angle) else angle)
            c = (-sin(below) - sin(radians(lat)) * sin(sun)) / (cos(radians(lat)) * cos(sun))
            if not -1 <= c <= 1:
                return None
            guess = noon(guess) + side * degrees(acos(c)) / 15
        return guess

    middle = noon(12 - lon / 15)
    rise, fall = at(0.833, -1, middle - 6), at(0.833, 1, middle + 6)
    if rise is None or fall is None:
        return None
    shadow = 2 if hanafi else 1
    asr = at(lambda sun: -degrees(atan(1 / (shadow + tan(radians(abs(lat - sun)))))), 1, middle + 4)
    # Far north and south, twilight can last all night: then a part of the night by the angle is used
    night = 24 - (fall - rise)
    dawn, dusk = at(fajr, -1, middle - 7), at(isha, 1, middle + 7)
    dawn = max(dawn if dawn is not None else -99, rise - night * fajr / 60)
    if after:  # Umm al-Qura gives two hours in Ramadan, for iftar
        from wallpaper_core import to_hijri
        after += 30 if to_hijri(day)[1] == 9 else 0
    dusk = fall + after / 60 if after else min(dusk if dusk is not None else 99, fall + night * isha / 60)
    midnight = dt.datetime(day.year, day.month, day.day, tzinfo=UTC)
    return {name: midnight + dt.timedelta(minutes=floor(h * 60 + 0.5)) for name, h in
            zip(("Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha"), (dawn, rise, middle, asr, fall, dusk))}


def next_prayer(now: dt.datetime, lat, lon, method="karachi", hanafi=True) -> tuple[str, dt.datetime] | None:
    """The next of the five prayers after this moment, which must know its time zone."""
    today = now.astimezone(UTC).date()
    for n in (-1, 0, 1, 2):
        for name, t in (times(today + dt.timedelta(days=n), lat, lon, method, hanafi) or {}).items():
            if name in NAMES and t > now:
                return name, t
    return None


def fasting(now: dt.datetime, lat, lon, method="karachi", offset: int | None = None) -> tuple[dt.datetime, dt.datetime] | None:
    """When sehri ends and when iftar is, for the fast that is on or comes next. With a Hijri offset,
    only if that day is in Ramadan. Sehri ends CARE minutes before Fajr and iftar is as long after sunset."""
    from wallpaper_core import to_hijri
    today, care = now.astimezone(UTC).date(), dt.timedelta(minutes=CARE)
    for n in (-1, 0, 1, 2):
        day = today + dt.timedelta(days=n)
        t = times(day, lat, lon, method)
        if t and t["Maghrib"] + care > now:
            return (t["Fajr"] - care, t["Maghrib"] + care) if offset is None or to_hijri(day, offset)[1] == 9 else None
    return None


def light(now: dt.datetime, city: dict | None) -> tuple[str, dt.datetime]:
    """"dawn", "day", "dusk" or "night", and until when. Without a city it goes by the clock."""
    parts = []
    for n in (-1, 0, 1):
        day = now.date() + dt.timedelta(days=n)
        t = times(day, city["lat"], city["lon"]) if city else None
        if t:
            hour = dt.timedelta(hours=1)
            parts += [(t["Fajr"], "dawn"), (t["Sunrise"] + hour, "day"), (t["Maghrib"] - hour, "dusk"), (t["Isha"], "night")]
        else:
            start = dt.datetime(day.year, day.month, day.day).astimezone(now.tzinfo)
            parts += [(start + dt.timedelta(hours=h), name) for h, name in ((5, "dawn"), (7, "day"), (17, "dusk"), (19, "night"))]
    parts.sort(key=lambda p: p[0])
    i = max((i for i, p in enumerate(parts) if p[0] <= now), default=0)
    return parts[i][1], parts[min(i + 1, len(parts) - 1)][0]


def ramadan(day: dt.date, hijri_offset: int) -> str:
    """"46 days to Ramadan", or which day of it this is."""
    from wallpaper_core import to_hijri
    _, m, d = to_hijri(day, hijri_offset)
    if m == 9:
        return f"Ramadan, day {d}"
    n = 1
    while to_hijri(day + dt.timedelta(days=n), hijri_offset)[1] != 9:
        n += 1
    return "Ramadan starts tomorrow" if n == 1 else f"{n} days to Ramadan"
