"""How the wallpapers are sorted: categories, collections that fill themselves, days of the year, hours of the
day, colours and feels. A group is written like "kind:sea", and several joined with "+" narrow each other
down: "kind:sea+colour:blue+time:dawn".

Several of the collections and the words that find their pictures were adapted from Riwaq by Nayeem Mirza
(https://github.com/mirza-n-islam/Riwaq, MIT licence, see NOTICE.md).
"""
from __future__ import annotations

import datetime as dt
import functools
import random
import re

KINDS = {"mosques": "Mosques", "sky": "Sky", "sea": "Sea", "lakes": "Lakes", "mountains": "Mountains", "forest": "Forest",
         "desert": "Desert", "fields": "Fields", "flowers": "Flowers", "paths": "Paths", "mist": "Mist", "night": "Night",
         "patterns": "Patterns"}
COLOURS = ("blue", "teal", "green", "gold", "rose", "violet", "grey")
FEELS = ("quiet", "bright", "dark", "nature", "mosques")
OUTSIDE = ("sky", "sea", "lakes", "mountains", "forest", "desert", "fields", "flowers", "paths", "mist", "night")


@functools.cache
def _words(*starts):
    return re.compile(r"\b(?:" + "|".join(starts) + ")")


def _has(x, *starts) -> bool:
    """Does its name, its tags or its category have a word that begins with one of these?"""
    return bool(_words(*starts).search(x["words"]))


def _night(x):
    return x["kind"] == "night" or _has(x, "night", "stars?\\b", "starry", "milky", "aurora", "crescent", "galaxy", "moonl")


def _in(*kinds):
    return lambda x: x["kind"] in kinds


def _dawn(x):
    return _has(x, "dawn", "fajr", "first light", "sunrise", "daybreak", "morning") and not _has(x, "star", "night")


def _dusk(x):
    return _has(x, "sunset", "dusk", "maghrib", "evening", "twilight", "last light", "golden hour")


def _day(x):
    return not _night(x) and not _dusk(x) and x["kind"] in OUTSIDE and "dark" not in x["look"]


def _pray(x):
    return _has(x, "jaynamaz", "janamaz", "prayer", "mat by", "pray\\b", "rug", "mihrab", "rows are") and not _has(x, "prayer flag")


# name, what it is, which wallpapers belong to it
TIMES = {"dawn": ("Dawn", "", _dawn), "day": ("Daylight", "", _day), "dusk": ("Sunset", "", _dusk), "night": ("Night", "", _night)}
HOURS = {
    "morning": ("Morning calm", "Soft light to begin the day", lambda x: _dawn(x) or _day(x) and "bright" in x["look"]),
    "friday": ("Friday serenity", "Domes, courtyards, a place to pray", lambda x: x["kind"] == "mosques" and not _night(x) or _pray(x)),
    "evening": ("Evening reflection", "The colours that follow the sun", _dusk),
    "night": ("Night of stillness", "Moon, stars and little else", _night),
}
SETS = {
    "quiet": ("Sakinah", "The calmest of them all", lambda x: "quiet" in x["look"]),
    "painted": ("Painted light", "Places from a dream", lambda x: "painted" in x["sets"]),
    "haramain": ("Makkah and Madinah", "The two holy mosques", lambda x: "haramain" in x["sets"]),
    "water": ("By still water", "Lakes, shores and slow rivers", lambda x: (x["kind"] in ("lakes", "sea") or _has(x, "river", "reflection", "shore")) and not _night(x)),
    "domes": ("Domes and courtyards", "Stone, shade and open sky", lambda x: x["kind"] == "mosques" or _has(x, "dome", "courtyard", "arch(?:es|way|\\b)", "minaret")),
    "moon": ("Under the moon", "Crescents and moonlit water", lambda x: _has(x, "moon", "crescent")),
    "empty": ("Almost nothing", "For a desktop full of icons", lambda x: _has(x, "minimal") or {"quiet", "clear"} <= set(x["look"]) and x["kind"] in ("sky", "mist", "patterns", "desert")),
    "rain": ("Mist and rain", "For slow mornings", lambda x: x["kind"] == "mist" or _has(x, "mist", "fog", "rain\\b", "haze")),
    "green": ("Green places", "Forests, moss and open hills", lambda x: "green" in x["look"] and x["kind"] in OUTSIDE or x["kind"] == "forest" and "teal" in x["look"]),
    "snow": ("Snow and silence", "White hills and frozen lakes", lambda x: _has(x, "snow", "winter", "ice\\b", "icy", "frost", "frozen")),
    "stars": ("After Isha", "Dark skies, easy on the eyes", lambda x: x["kind"] == "night" and "dark" in x["look"] or _has(x, "stars", "milky", "aurora")),
    "pray": ("A place to pray", "Rugs, lamps and window light", _pray),
    "pattern": ("Quiet geometry", "Screens, plaster and shade", lambda x: x["kind"] == "patterns" or _has(x, "geometry", "lattice", "pattern")),
    "alone": ("A road ahead", "Paths, doors and bridges", lambda x: x["kind"] == "paths" or _has(x, "path", "road", "door", "bridge", "gate\\b")),
    "garden": ("Gardens", "Flowers and first green", lambda x: x["kind"] == "flowers" or _has(x, "garden", "blossom", "flower", "spring", "meadow")),
}
DAYS = {
    "jumuah": ("Jumu'ah", "", HOURS["friday"][2]),
    "white": ("White days", "", lambda x: _has(x, "full moon", "moonl", "moon\\b")),
    "ramadan": ("Ramadan", "", lambda x: "ramadan" in x["sets"] or _has(x, "crescent", "lantern", "lamp") or _pray(x)),
    "lastten": ("Last ten nights", "", lambda x: _night(x) and (x["kind"] in ("night", "mosques"))),
    "eid": ("Eid", "", lambda x: not _night(x) and (_has(x, "garden", "flower", "blossom", "eid") or x["kind"] == "mosques" and "bright" in x["look"])),
    "hajj": ("Days of Hajj", "", lambda x: "haramain" in x["sets"] or x["kind"] == "desert" and not _night(x)),
    "ashura": ("Ashura", "", lambda x: x["kind"] == "sea" and not _night(x)),
}
CATEGORIES = [*(f"kind:{k}" for k in KINDS), "set:painted", "set:haramain", "set:pray"]  # and the other sets are the collections
GROUPS = {"kind": {k: (name, "", _in(k)) for k, name in KINDS.items()}, "set": SETS, "day": DAYS, "hour": HOURS, "time": TIMES,
          "colour": {c: (c.capitalize(), "", lambda x, c=c: c in x["look"]) for c in COLOURS},
          "feel": {"quiet": ("Quiet", "", lambda x: "quiet" in x["look"]), "bright": ("Bright", "", lambda x: "bright" in x["look"]),
                   "dark": ("Dark", "", lambda x: "dark" in x["look"]), "nature": ("Nature", "", _in(*OUTSIDE)),
                   "mosques": ("Mosques", "", _in("mosques"))}}
ORDERS = {"new": "Mixed", "light": "Light first", "dark": "Dark first", "colour": "By colour", "name": "A to Z"}


def described(name: str, x: dict, look: list[str]) -> dict:
    """An entry of the catalogue with everything the rules look at."""
    title = x.get("title") or name.replace("-", " ")
    return {**x, "look": look, "sets": x.get("sets", ()), "words": f"{title} {x.get('tags', '')}".casefold().replace("_", " ")}


def is_group(which: str) -> bool:
    return all(name in GROUPS.get(group, ()) or group == "like" and name for group, _, name in (w.partition(":") for w in which.split("+")))


def belongs(x: dict, which: str) -> bool:
    """Is this entry in all of these groups?"""
    return all(GROUPS[group][name][2](x) for group, _, name in (w.partition(":") for w in which.split("+")) if group != "like")


def title(which: str) -> str:
    group, _, name = which.split("+")[0].partition(":")
    return "More like it" if group == "like" else GROUPS[group][name][0] if group in GROUPS and name in GROUPS[group] else ""


def likeness(a: dict, b: dict) -> float:
    """How much two wallpapers have in common: colours, category, collections and words."""
    skip = ("quiet", "bright", "dark", "clear", "cover")
    ca, cb = [w for w in a["look"] if w not in skip], [w for w in b["look"] if w not in skip]
    words = {w for w in re.findall(r"[a-z]{4,}", a["words"])} & {w for w in re.findall(r"[a-z]{4,}", b["words"])}
    return (3 * len(set(ca) & set(cb)) + 2 * bool(ca and cb and ca[0] == cb[0]) + 4 * (a["kind"] == b["kind"])
            + 1.5 * len({"quiet", "bright", "dark"} & set(a["look"]) & set(b["look"])) + 1.5 * len(words)
            + 2 * bool(set(a["sets"]) & set(b["sets"])))


def ordered(items: list, order: str, entry) -> list:
    """items in this order. entry(item) is its catalogue entry, or None for the user's own."""
    look = lambda i: (entry(i) or {}).get("look", ())  # noqa: E731
    if order == "light":
        return sorted(items, key=lambda i: ("dark" in look(i)) - ("bright" in look(i)))
    if order == "dark":
        return sorted(items, key=lambda i: ("bright" in look(i)) - ("dark" in look(i)))
    if order == "colour":
        return sorted(items, key=lambda i: next((COLOURS.index(w) for w in look(i) if w in COLOURS), 9))
    if order == "name":
        return sorted(items, key=lambda i: (entry(i) or {"words": "~"})["words"])
    mixed = list(items)
    random.Random(dt.date.today().toordinal()).shuffle(mixed)
    return mixed


def hour_now(now: dt.datetime, city: dict | None = None) -> str:
    """Which of HOURS suits this moment: Fridays until sunset, then by the light."""
    import prayer
    part = prayer.light(now.astimezone(), city)[0]
    if part == "night":
        return "night"
    if part == "dusk":
        return "evening"
    if now.weekday() == 4:
        return "friday"
    return "morning" if now.hour < 15 else "evening"


def day_now(today: dt.date, hijri_offset: int) -> str | None:
    """Which of DAYS it is, if any."""
    from wallpaper_core import to_hijri
    _, m, d = to_hijri(today, hijri_offset)
    if m == 9:
        return "lastten" if d > 20 else "ramadan"
    if (m == 10 and d <= 3) or (m == 12 and d in (10, 11, 12, 13)):
        return "eid"
    if m == 12 and d < 10:
        return "hajj"
    if m == 1 and d in (9, 10):
        return "ashura"
    if today.weekday() == 4:
        return "jumuah"
    return "white" if d in (13, 14, 15) else None
