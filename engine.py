"""Noor al-Qalb: the engine, shared by Windows, macOS and Linux (see desktop/ for what differs).

    pythonw engine.py                   run the background loop (used by the Startup shortcut)
    python  engine.py -once             render today's wallpaper, set it, exit
    python  engine.py -preview DATE MOOD  render a preview PNG into previews/ (MOOD may be "-")
    python  engine.py -stop             ask a running engine, and the widget, to exit
    pythonw engine.py -widget           the time and weather on the desktop (the engine starts it)

Rendered wallpapers, log and lock are in the data folder: %LOCALAPPDATA%\\NoorWallpaper,
~/Library/Application Support/NoorWallpaper or ~/.local/share/NoorWallpaper.
config.json, state.json, saved/ and your own backgrounds/ are next to this file, or in that
same folder for the installed app, where updates don't touch them.

For tests: NOOR_DATA=<folder> replaces the data folder, NOOR_DRY_RUN=1 renders
without changing the desktop.
"""
from __future__ import annotations

import datetime as dt
import functools
import json
import logging
import os
import random
import re
import shutil
import subprocess
import sys
import threading
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path
from urllib.parse import quote

import desktop
import library

VERSION = "1.4.0"
ROOT = Path(__file__).resolve().parent  # program files: read-only in the installed app
FROZEN = bool(getattr(sys, "frozen", False))  # True in the installed app
DATA_DIR = Path(os.environ.get("NOOR_DATA") or desktop.data_dir())
HOME = DATA_DIR if FROZEN else ROOT  # the user's own files
CONFIG_PATH = HOME / "config.json"
STATE_PATH = HOME / "state.json"
LOG_PATH = DATA_DIR / "engine.log"
LOCK_PATH = DATA_DIR / "engine.lock"

MOODS = ["anxious", "sad", "angry", "lonely", "unmotivated", "overwhelmed",
         "rizq", "grateful", "hopeful", "driven"]  # the same in wallpaper_core, which is slow to import
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
KEEP_FILES = 3
HISTORY = 1500  # ids of ayat and ahadith already shown, so 1000+ entries come round before repeats

SHOWS = ("turns", "ayah", "hadith", "both")  # turns: an ayah one day, a hadith the next
SOURCES = ("both", "mine", "noor", "favourites")  # or groups of library.py, such as "kind:sea+colour:blue"
LANGUAGES = ("en", "bn")
MOST_PHOTOS = 200

DEFAULT_CONFIG = {
    "show": "ayah",
    "long_texts": False,
    "language": "en",
    "hadith_arabic": True,
    "hadith_grade": False,
    "photos": "both",
    "favourites": [],
    "hijri_offset": -1,
    "text_side": "auto",
    "backgrounds_dir": "backgrounds",
    "check_interval_minutes": 10,
    "mood_resets_daily": True,
    "photo_follows_mood": True,
    "soften_photos": True,
    "light_follows_day": False,
    "text_font": "modern",
    "theme": "night",
    "accent": "gold",
    "window": None,
}
DEFAULT_WIDGET = {  # the time and weather on the desktop, see widget.py
    "on": False, "time": True, "date": True, "hijri": True, "weather": False, "fahrenheit": False,
    "prayer": False, "fasting": "off", "ramadan": False, "method": "karachi", "hanafi": True,
    "dhikr": False, "note_on": False, "note": "", "font": "elegant", "colour": "auto", "size": "m", "hours": "auto",
    "city": None, "slots": None,
}
if not desktop.HAS_INSTALLER:
    DEFAULT_CONFIG["start_at_login"] = True

log = logging.getLogger("noor")
DRAWING = threading.Lock()  # the fonts can only be used by one thread at a time


# ── setup ────────────────────────────────────────────────────────────
def setup_logging():
    if log.handlers:
        return
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    h = RotatingFileHandler(LOG_PATH, maxBytes=200_000, backupCount=1, encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%Y-%m-%d %H:%M:%S"))
    log.addHandler(h)
    log.setLevel(logging.INFO)


def _read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default
    except Exception as e:  # corrupt file: keep running on defaults
        log.warning("could not read %s: %s", path.name, e)
        return default


def _write_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        _write_json(CONFIG_PATH, DEFAULT_CONFIG)
        if FROZEN:  # first run of the installed app: show where the user's photos go
            for m in MOODS:
                (HOME / "backgrounds" / m).mkdir(parents=True, exist_ok=True)
    cfg = dict(DEFAULT_CONFIG)
    saved = _read_json(CONFIG_PATH, {})
    if saved and "text_font" not in saved:  # 1.3 and older wrote these by themselves: now an ayah alone, where it reads best
        if saved.get("show") == "both" or (saved.get("show") == "turns" and "favourites" not in saved):
            saved["show"] = "ayah"
        if saved.get("text_side") == "right":
            saved["text_side"] = "auto"
        saved["text_font"] = DEFAULT_CONFIG["text_font"]
        _write_json(CONFIG_PATH, saved)
    cfg.update(saved)
    if cfg["show"] not in SHOWS:
        cfg["show"] = "ayah"
    if cfg["photos"] == "set:ramadan":
        cfg["photos"] = "day:ramadan"
    if cfg["photos"] not in SOURCES and not library.is_group(str(cfg["photos"])):
        cfg["photos"] = "both"
    if cfg["language"] not in LANGUAGES:
        cfg["language"] = "en"
    cfg["widget"] = {**DEFAULT_WIDGET, **(cfg.get("widget") or {})}
    if cfg["widget"]["fasting"] not in ("off", "ramadan", "always"):
        cfg["widget"]["fasting"] = "off"
    if cfg["text_font"] not in ("elegant", "classic", "modern"):
        cfg["text_font"] = "modern"
    if cfg["text_side"] not in ("auto", "left", "centre", "right"):
        cfg["text_side"] = "auto"
    return cfg


def change_config(**new) -> dict:
    """Change these settings in config.json and leave the rest of the file as it is."""
    load_config()  # writes the file on the first run
    old = _read_json(CONFIG_PATH, {})
    if "widget" in new:
        new["widget"] = {**(old.get("widget") or {}), **new["widget"]}
    _write_json(CONFIG_PATH, {**old, **new})
    return load_config()


def load_state(cfg: dict | None = None, today: dt.date | None = None) -> dict:
    """Read state.json, applying the daily reset. mood_date is the day the
    state belongs to: on a new day shuffle and photo go back to 0 and, if
    mood_resets_daily, the mood is cleared."""
    cfg = cfg or load_config()
    today = today or dt.date.today()
    st = {"mood": None, "mood_date": None, "shuffle": 0, "photo": 0, "last_rendered": None}
    st.update(_read_json(STATE_PATH, {}))
    if st.get("mood_date") != today.isoformat():
        if cfg["mood_resets_daily"]:
            st["mood"] = None
            for k in BOARD:
                st.pop(k, None)
        st["shuffle"] = st["photo"] = 0
        st["mood_date"] = today.isoformat()
    if st.get("mood") not in MOODS:
        st["mood"] = None
    if not st["mood"] or st.get("mood2") not in MOODS or st["mood2"] == st["mood"]:
        st.pop("mood2", None)
    return st


def save_state(st: dict):
    _write_json(STATE_PATH, st)


# ── backgrounds ──────────────────────────────────────────────────────
def backgrounds_dir(cfg) -> Path:
    d = Path(cfg["backgrounds_dir"])
    return d if d.is_absolute() else HOME / d


BOARD = ("mood2", "colour", "feel")  # what the moodboard adds to a mood, all of it optional
RIWAQ = "https://github.com/mirza-n-islam/Riwaq"


@functools.cache
def catalog() -> dict[str, dict]:
    """What is known about Noor's wallpapers, by file name without its ending: kind, by, title, sets and look."""
    out = {Path(p["file"]).stem: p for p in json.loads((ROOT / "sources" / "photos.json").read_text(encoding="utf-8"))}
    own = json.loads((ROOT / "wallpapers" / "kinds.json").read_text(encoding="utf-8"))
    out |= {name: {"kind": kind, "by": "Noor", "sets": ["painted"]} for name, kind in own.items()}
    looks = json.loads((ROOT / "sources" / "looks.json").read_text(encoding="utf-8"))
    return {name: library.described(name, p, looks.get(name, "").split()) for name, p in out.items()}


def about(p: Path) -> dict:
    """Name, maker and page of a wallpaper that comes with Noor, for people to see. Empty for the user's own."""
    x = catalog().get(p.stem)
    if not x:
        return {}
    name = Path(x["title"]).stem if x.get("title") and "riwaq" not in x else x.get("title") or p.stem.replace("-", " ").capitalize()
    if " " not in name:
        name = name.replace("-", " ")
    name = re.sub(r"\s*\((Unsplash|\d+)\)|\s+\d{6,}$", "", name.replace("_", " ")).strip(" .")
    page = None
    if x.get("riwaq"):
        page = RIWAQ
    elif x.get("title"):
        page = "https://commons.wikimedia.org/wiki/File:" + quote(x["title"])
    return {"name": name, "by": "Riwaq" if x["by"].startswith("Riwaq") else x["by"], "page": page, "kind": library.KINDS[x["kind"]]}


def fits(p: Path, colour: str | None = None, feel: str | None = None) -> bool:
    """Does it have this colour and this feel?"""
    x = catalog().get(p.stem)
    return bool(x) and all(library.belongs(x, w) for w in (colour and f"colour:{colour}", feel and f"feel:{feel}") if w)


def kind_of(p: Path) -> str | None:
    return catalog().get(p.stem, {}).get("kind")


def background_roots(cfg) -> list[Path]:
    """The user's folder, plus the photos and wallpapers that come with Noor."""
    return [backgrounds_dir(cfg), ROOT / "backgrounds" if FROZEN else ROOT / "wallpapers" / "desktop"]


def _images(d: Path) -> list[Path]:
    return sorted(p for p in d.iterdir() if p.suffix.lower() in IMAGE_EXTS and p.is_file()) if d.is_dir() else []


def _own(cfg, p: Path) -> bool:
    """Is it one of the user's photos? From source, where all photos share one folder, only those
    added in the window count, whose names start with my-."""
    return p.is_relative_to(backgrounds_dir(cfg)) if FROZEN else p.name.startswith("my-")


def mood_of(p: Path) -> str | None:
    return p.parent.name if p.parent.name in MOODS else None


def my_photos(cfg) -> list[Path]:
    """The user's photos, newest first."""
    d = backgrounds_dir(cfg)
    files = [p for sub in ("", *MOODS) for p in _images(d / sub) if _own(cfg, p)]
    return sorted(files, key=lambda p: p.stat().st_mtime, reverse=True)


def noor_photos(cfg) -> list[Path]:
    """Every photo that comes with Noor."""
    return [p for d in background_roots(cfg) if not (FROZEN and d == backgrounds_dir(cfg))
            for sub in ("", *MOODS) for p in _images(d / sub) if not _own(cfg, p)]


def favourites(cfg) -> list[Path]:
    """The photos with a heart, newest first."""
    return [p for n in reversed(cfg["favourites"]) if (p := find_photo(cfg, n))]


def photos_in(cfg, which: str) -> list[Path]:
    """What the window lists: "both" for all of them, "mine", "noor", "favourites",
    or groups of library.py such as "kind:sea+colour:blue". "like:" and a name lists those most like that one."""
    if which == "favourites":
        return favourites(cfg)
    if which == "mine":
        return my_photos(cfg)
    if ":" in which:
        known, every = catalog(), noor_photos(cfg)
        if which.startswith("like:"):
            one = known.get(which.split("+")[0][5:])
            every = sorted((p for p in every if one and p.stem in known and known[p.stem] is not one),
                           key=lambda p: -library.likeness(one, known[p.stem]))[:48]
        return [p for p in every if p.stem in known and library.belongs(known[p.stem], which)]
    return (my_photos(cfg) if which == "both" else []) + noor_photos(cfg)


def search(cfg, text: str) -> list[Path]:
    """The wallpapers whose name, category, collection, colour, look or mood has every one of these words."""
    words = text.casefold().split()

    def known(p):
        x, a = catalog().get(p.stem, {}), about(p)
        return " ".join([a.get("name", ""), a.get("kind", ""), x.get("words", ""), *(name for name, _, rule in [*library.SETS.values(), *library.DAYS.values(), *library.TIMES.values()] if x and rule(x)),
                         *(w for w in x.get("look", ()) if w not in ("clear", "cover")),
                         mood_of(p) or "", "" if a else "my photo"]).casefold()
    return [p for p in photos_in(cfg, "both") if all(w in known(p) for w in words)]


def set_favourite(cfg, p: Path, on: bool) -> dict:
    name = _name(cfg, p)
    return change_config(favourites=[n for n in cfg["favourites"] if n != name] + [name] * on)


def list_for(cfg, st, today: dt.date | None = None) -> list[Path]:
    """The photos for this mood and what the moodboard adds to it. Without any of that, Ramadan and Eid
    have pictures of their own. What was asked for is let go one by one if nothing has it all."""
    mood, mood2, colour, feel = (st.get(k) for k in ("mood", *BOARD))
    here = list_backgrounds(cfg, mood)
    if cfg["photo_follows_mood"] and mood and mood2:
        here = list(dict.fromkeys(here + list_backgrounds(cfg, mood2)))
    if colour or feel:
        every = photos_in(cfg, cfg["photos"])
        for pool, c, f in ((here, colour, feel), (every, colour, feel), (noor_photos(cfg), colour, feel), (every, colour, None)):
            if (c or f) and len(found := [p for p in pool if fits(p, c, f)]) > (3 if pool is here else 0):
                return found
        return here
    if not mood and today and cfg["photos"] in ("both", "noor") and is_ramadan_or_eid(cfg, today):
        return photos_in(cfg, "day:ramadan") or here
    return here


def is_ramadan_or_eid(cfg, today: dt.date) -> bool:
    from wallpaper_core import to_hijri
    _, m, d = to_hijri(today, int(cfg["hijri_offset"]))
    return m == 9 or (m == 10 and d <= 3) or (m == 12 and d == 10)


def list_backgrounds(cfg, mood: str | None = None) -> list[Path]:
    """Noor's photos for this mood, or all of them without one, and with them the user's own: those
    for any mood and those for this one. The photos setting narrows it to "mine", "noor", "favourites"
    or one category or collection, such as "kind:sea"; if that has none for the mood, the whole of it is used."""
    mood = mood if cfg["photo_follows_mood"] else None
    every = noor_photos(cfg)
    noor = [p for p in every if mood_of(p) == mood] or every if mood else every
    all_mine = sorted(my_photos(cfg))
    mine = [p for p in all_mine if mood_of(p) in (None, mood)]
    which = cfg["photos"]
    if which == "favourites" and (liked := favourites(cfg)):
        return [p for p in liked if mood and mood_of(p) == mood] or liked
    if ":" in which and (same := photos_in(cfg, which)):
        return [p for p in same if mood and mood_of(p) == mood] or same
    if which == "noor":
        return noor or mine
    if cfg["photos"] == "mine":
        return mine or all_mine or noor
    return noor + mine or all_mine


def add_photo(cfg, src: Path) -> Path:
    """Copy a photo into the user's folder, upright and no bigger than a large screen needs."""
    from PIL import Image, ImageOps
    if len(my_photos(cfg)) >= MOST_PHOTOS:
        raise ValueError(f"there is room for {MOST_PHOTOS} photos")
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im)
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            im = Image.alpha_composite(Image.new("RGBA", im.size, (13, 23, 41, 255)), im)
        im = im.convert("RGB")
        im.thumbnail((4096, 4096), Image.LANCZOS)
        d = backgrounds_dir(cfg)
        d.mkdir(parents=True, exist_ok=True)
        n = time.time_ns() // 1_000_000
        while (d / f"my-{n}.jpg").exists():
            n += 1
        tmp = d / f"my-{n}.tmp"
        im.save(tmp, "JPEG", quality=92)
    return tmp.replace(d / f"my-{n}.jpg")


def move_photo(cfg, p: Path, mood: str | None) -> Path:
    """Show it only for this mood, or for any with None."""
    to = backgrounds_dir(cfg) / (mood or "") / p.name
    if to == p:
        return p
    to.parent.mkdir(parents=True, exist_ok=True)
    if to.exists():
        raise ValueError("that mood already has a photo with this name")
    return p.replace(to)


def remove_photo(cfg, p: Path) -> bool:
    """Delete the copy the window made. A photo that was put in the folder by hand may be the only
    one, so it is moved to "removed photos" instead, and this returns False."""
    if re.fullmatch(r"my-\d+\.jpg", p.name):
        p.unlink()
        return True
    to = HOME / "removed photos" / p.name
    to.parent.mkdir(parents=True, exist_ok=True)
    while to.exists():
        to = to.with_name("_" + to.name)
    shutil.move(p, to)
    return False


def _name(cfg, p: Path) -> str:
    return next(p.relative_to(r).as_posix() for r in background_roots(cfg) if p.is_relative_to(r))


def _photo_turn(cfg, st, today) -> str:
    mood = st.get("mood") if cfg["photo_follows_mood"] else None
    return f"{today.isoformat()}|{mood or '-'}|{st.get('photo', 0)}" + "".join(f"|{k}:{st[k]}" for k in BOARD if st.get(k))


def find_photo(cfg, name: str | None) -> Path | None:
    """The file of a photo named in state.json."""
    return next((r / name for r in background_roots(cfg) if (r / name).is_file()), None) if name else None


def use_photo(cfg, st, p: Path, today: dt.date):
    """Use this photo until the day, the mood or the photo changes."""
    st["bg"], st["bg_for"] = _name(cfg, p), _photo_turn(cfg, st, today)


def choose_background(cfg, st, today: dt.date) -> Path | None:
    """One photo per day and mood, seeded, skipping the ones used most recently.
    Remembered in state (bg, bg_for), so a re-render keeps the same photo."""
    want = _photo_turn(cfg, st, today)
    if st.get("bg_for") == want and (same := find_photo(cfg, st.get("bg"))):
        return same
    by_name = {}
    for p in list_for(cfg, st, today):
        by_name.setdefault(_name(cfg, p), p)
    if not by_name:
        return None
    clear = {n: p for n, p in by_name.items() if "clear" in catalog().get(p.stem, {"look": ["clear"]})["look"]}
    if len(clear) > 3 and cfg["photos"] != "favourites":  # what comes by itself is easy to read a text on
        by_name = clear
    recent = st.get("recent_bg") or ([st["bg"]] if st.get("bg") else [])
    used = [n for n in recent if n in by_name][-(len(by_name) * 2 // 3):] if len(by_name) > 1 else []
    pick = random.Random(f"bg|{want}").choice([n for n in by_name if n not in used])
    st["bg"], st["bg_for"] = pick, want
    st["recent_bg"] = ([n for n in recent if n != pick] + [pick])[-400:]
    return by_name[pick]


# ── what is on screen, and what was shown before ─────────────────────
def shows(cfg, st, today) -> str:
    """"ayah", "hadith" or "both". With turns, a shuffle also swaps between ayah and hadith."""
    if cfg["show"] != "turns":
        return cfg["show"]
    return "hadith" if (today.toordinal() + 1 + int(st.get("shuffle", 0))) % 2 else "ayah"


def picks_key(cfg, today, st) -> str:
    return (f"{today.isoformat()}|{st.get('mood') or '-'}|{st.get('shuffle', 0)}"
            f"|{shows(cfg, st, today)}|{'long' if cfg['long_texts'] else 'short'}" 
            + ("|bn" if cfg["language"] == "bn" else "") + (f"|and:{st['mood2']}" if st.get("mood2") else ""))


def seen_before(st, key) -> list[str]:
    """Ids shown before `key`, oldest first. Rendering the same key again therefore
    gives the same ayah and hadith."""
    out = []
    for k, *ids in st.get("history", []):
        if k == key:
            break
        out += ids
    return out


def remember(st, key, sel):
    ids = [x["id"] for x in sel.shown]
    hist = st.get("history", [])
    if not any(h[0] == key for h in hist):
        hist.append([key, *ids])
    st["history"] = hist[-HISTORY:]
    st["current"] = ids


def current_picks(st) -> list[dict]:
    """The ayah, the hadith or both that are on the wallpaper right now."""
    import wallpaper_core as core
    by_id = {x["id"]: x for language in dict.fromkeys(("en", load_config()["language"]))
             for items in core.load_content(language=language).values() for x in items}
    return [by_id[i] for i in st.get("current") or [] if i in by_id]


def picks_text(picks, grades=False) -> str:
    from wallpaper_core import quoted

    def one(x):
        if "arabic" not in x:
            arabic = f"{x['ar']}\n\n" if x.get("ar") else ""
            grade = f", {x['grade']}" if grades and x.get("grade") else ""
            return f"{arabic}{x['text']}\n({x['ref']}{grade})\n"
        by = f", {x['by']}" if x.get("by") else ""
        return f"{x['arabic']}\n\n{quoted(x['meaning'])}\n({x['ref']}{by})\n"
    return "\n".join(one(x) for x in picks)


SUNNAH = {"Sahih al-Bukhari": "bukhari", "Sahih Muslim": "muslim", "Jami' at-Tirmidhi": "tirmidhi",
          "Sunan Abi Dawud": "abudawud", "Sunan Ibn Majah": "ibnmajah", "Sunan an-Nasa'i": "nasai"}


def source_url(x) -> str | None:
    """The page where this ayah or hadith can be read in full, with explanation."""
    language = x.get("language", "en")
    if "arabic" in x:
        s, a = re.search(r"(\d+):(\d+)", x.get("page", x["ref"])).groups()
        key = "bengali_rwwad" if language == "bn" else "english_saheeh" if x.get("by") == "Saheeh International" else "english_rwwad"
        return f"https://quranenc.com/{language}/browse/{key}/{s}/{a}"
    if x["id"].startswith("he"):
        return f"https://hadeethenc.com/{language}/browse/hadith/{x['id'][2:]}"
    m = re.match(r"(.+?) (\d+)", x["ref"])
    return f"https://sunnah.com/{SUNNAH[m[1]]}:{m[2]}" if m and m[1] in SUNNAH else None


def current_image() -> Path | None:
    return max(DATA_DIR.glob("wallpaper_*.png"), default=None)


def save_copy() -> Path:
    """Copy the current wallpaper into saved/, so it isn't cleaned up."""
    src = current_image()
    if not src:
        raise FileNotFoundError(2, "no wallpaper yet")
    out = HOME / "saved" / f"noor_{dt.datetime.now():%Y-%m-%d_%H%M%S}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, out)
    return out


# ── render + set ─────────────────────────────────────────────────────
def light_now(cfg) -> str:
    """The part of the day the photo takes its light from: "dawn", "dusk", "night", or "day" for as it is."""
    if not cfg["light_follows_day"]:
        return "day"
    import prayer
    return prayer.light(dt.datetime.now().astimezone(), cfg["widget"]["city"])[0]


def render_key(cfg, today, st, size, light="day") -> str:
    return (f"{picks_key(cfg, today, st)}|{st.get('bg') or '-'}|{size[0]}x{size[1]}|{cfg['hijri_offset']}"
            f"|{cfg['text_side']}|{cfg['text_font']}|{'soft' if cfg['soften_photos'] else 'plain'}|{cfg['language']}|{'arabic' if cfg['hadith_arabic'] else '-'}|{'grade' if cfg['hadith_grade'] else '-'}|{light}|plain text")


def set_wallpaper(path: Path):
    if not os.environ.get("NOOR_DRY_RUN"):
        desktop.set_wallpaper(path)


def _cleanup_old():
    files = sorted(DATA_DIR.glob("wallpaper_*.png"))
    for p in files[:-KEEP_FILES]:
        try:
            p.unlink()
        except OSError:
            pass


def draw(cfg, st, today: dt.date, size, bg: Path | None, light="day"):
    """The wallpaper as (picture, what is on it), without setting or remembering anything."""
    import wallpaper_core as core
    with DRAWING:
        return core.render_wallpaper(
            today, st["mood"], size, background=bg, hijri_offset=int(cfg["hijri_offset"]), shuffle=int(st["shuffle"]),
            text_side=cfg["text_side"], seen=seen_before(st, picks_key(cfg, today, st)), soft=bool(cfg["soften_photos"]),
            what=shows(cfg, st, today), short=not cfg["long_texts"], language=cfg["language"], light=light,
            hadith_arabic=bool(cfg["hadith_arabic"]), hadith_grade=bool(cfg["hadith_grade"]), mood2=st.get("mood2"),
            text_font=cfg["text_font"])


def apply(force: bool = False) -> bool:
    """Render and set today's wallpaper if anything changed (or force).
    Safe to call from mood.pyw in-process. Returns True if it rendered."""
    setup_logging()
    desktop.prepare()
    cfg = load_config()
    today = dt.date.today()
    st = load_state(cfg, today)
    size = desktop.screen_size()
    bg = choose_background(cfg, st, today)
    light = light_now(cfg)
    key = render_key(cfg, today, st, size, light)
    stamp = f"_{dt.datetime.now():%H%M%S}" if desktop.NEW_NAME_EACH_TIME else ""
    out = DATA_DIR / f"wallpaper_{today.isoformat()}{stamp}.png"
    if not force and st.get("last_rendered") == key and any(DATA_DIR.glob(f"wallpaper_{today.isoformat()}*.png")):
        save_state(st)  # persist any daily reset
        return False

    t0 = time.perf_counter()
    pkey = picks_key(cfg, today, st)
    try:
        img, sel = draw(cfg, st, today, size, bg, light)
    except Exception:
        if bg is None:
            raise
        log.exception("photo background %s failed; using generated background", bg)
        st["bg"] = None
        img, sel = draw(cfg, st, today, size, None, light)
    remember(st, pkey, sel)
    st["text_box"] = sel.box
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = DATA_DIR / "render.tmp.png"
    img.save(tmp, optimize=False)
    for _ in range(5):  # Explorer can briefly hold the old file
        try:
            os.replace(tmp, out)
            break
        except PermissionError:
            time.sleep(0.2)
    set_wallpaper(out)
    st["last_rendered"] = key
    save_state(st)
    _cleanup_old()
    log.info("set %s  %s  %s  (%s, %s)  %.1fs", key, sel.what, " + ".join(x["ref"] for x in sel.shown),
             sel.ayah_reason, sel.hadith_reason, time.perf_counter() - t0)
    return True


# ── loop ─────────────────────────────────────────────────────────────
def _acquire_lock():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return desktop.lock(LOCK_PATH)


def stop_running(timeout: float = 20) -> bool:
    """Ask the engine to exit and wait until it has. True if none is running afterwards."""
    asked = desktop.ask_to_stop(DATA_DIR, LOCK_PATH)
    end = time.time() + timeout
    while time.time() < end:
        lock = _acquire_lock()
        if lock:
            lock.close()
            return True
        if not asked:
            return False
        time.sleep(0.2)
    return False


def _command(*args) -> list[str]:
    """How to start this program again."""
    if not FROZEN:
        return [sys.executable, str(ROOT / "engine.py"), *args]
    return [os.environ.get("APPIMAGE") or sys.executable, *args]


def window_command() -> list[str]:
    """How to open the Noor window."""
    return _command() if FROZEN else [sys.executable, str(ROOT / "mood.pyw")]


def start_widget(cfg=None):
    """Make sure the time and weather are on the desktop, if they are turned on."""
    if desktop.HAS_WIDGET and (cfg or load_config())["widget"]["on"]:
        import widget
        widget.start(cfg)


def start_in_background():
    """macOS and Linux have no installer to do this: when the window opens, make sure the engine
    is running, from this version, and starts at login."""
    if desktop.HAS_INSTALLER or not FROZEN or os.environ.get("NOOR_DRY_RUN"):
        return
    setup_logging()
    try:
        cmd = _command("-run")
        desktop.set_autostart(bool(load_config()["start_at_login"]), cmd)
        running = DATA_DIR / "engine.version"
        lock = _acquire_lock()
        if lock:
            lock.close()
        elif _read_text(running) == VERSION:
            return
        else:
            stop_running()
        env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")  # a program of its own, not a child
        subprocess.Popen(cmd, env=env, start_new_session=True, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        log.exception("could not start the engine")


def uninstall(everything=False):
    """Take the app away. The user's photos, settings and saved wallpapers stay, unless everything is True."""
    if not FROZEN:
        raise OSError("this copy runs from its source: use uninstall.bat, or delete the folder")
    if desktop.HAS_INSTALLER:
        desktop.uninstall(Path(sys.executable))  # stops the engine and asks about the files itself
        return
    stop_running()
    desktop.set_autostart(False, [])
    try:
        desktop.uninstall(Path(sys.executable))
    except Exception:
        start_in_background()  # still installed, so as it was
        raise
    if everything:
        shutil.rmtree(DATA_DIR, ignore_errors=True)


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def _trim_memory():
    """After a render, drop the big image buffers."""
    import gc
    gc.collect()
    desktop.trim_memory()


def run_loop():
    setup_logging()
    lock = _acquire_lock()
    if lock is None:
        log.info("another engine is already running; exiting")
        return
    log.info("engine %s started (pid %s)", VERSION, os.getpid())
    stop = desktop.Stopper(DATA_DIR)
    (DATA_DIR / "engine.version").write_text(VERSION, encoding="utf-8")
    last_full = 0.0
    last_day = None
    while True:
        try:
            interval = max(1, int(load_config()["check_interval_minutes"])) * 60
            now = time.time()
            today = dt.date.today()
            # date is checked every minute (cheap) so wake-after-midnight is quick;
            # the full state check runs every check_interval_minutes
            if today != last_day or now - last_full >= interval:
                if apply():
                    _trim_memory()
                last_full, last_day = now, today
            start_widget()
        except Exception:
            log.exception("check failed")
            last_full = time.time()
        if stop.wait(60):
            log.info("engine stopped")
            return


def preview(date_s: str, mood: str | None):
    import wallpaper_core as core
    desktop.prepare()
    cfg = load_config()
    day = dt.date.fromisoformat(date_s)
    mood = None if mood in (None, "-", "none") else mood
    files = list_backgrounds(cfg, mood)
    bg = random.Random(f"bg|{day.isoformat()}").choice(files) if files else None
    img, sel = core.render_wallpaper(day, mood, desktop.screen_size(), hijri_offset=int(cfg["hijri_offset"]),
                                     background=bg, text_side=cfg["text_side"], soft=bool(cfg["soften_photos"]),
                                     what=shows(cfg, {}, day), short=not cfg["long_texts"],
                                     language=cfg["language"], hadith_arabic=bool(cfg["hadith_arabic"]), hadith_grade=bool(cfg["hadith_grade"]), text_font=cfg["text_font"])
    out_dir = HOME / "previews"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"preview_{day}_{mood or 'none'}.png"
    img.save(out)
    print(out)
    print("hijri:", core.to_hijri(day, int(cfg["hijri_offset"])), "occasions:", sel.occasions)
    print(sel.what + ":", " + ".join(x["ref"] for x in sel.shown), f"({sel.ayah_reason}, {sel.hadith_reason})")


def main(argv):
    args = list(argv)
    if args:
        args[0] = args[0].lstrip("-").lower()  # accept -once / --once
    if args and args[0] == "once":
        apply(force=True)
    elif args and args[0] == "stop":
        ok = stop_running()
        if desktop.HAS_WIDGET and (DATA_DIR / "widget.lock").exists():
            import widget
            ok = widget.stop() and ok
        return 0 if ok else 1
    elif args and args[0] == "uninstall":
        try:
            uninstall(everything="-all" in args)
        except OSError as e:
            print(e)
            return 1
    elif args and args[0] == "widget":
        import widget
        widget.run()
    elif args and args[0] == "preview":
        if len(args) < 2:
            print("usage: engine.py -preview YYYY-MM-DD [MOOD|-]")
            return 2
        preview(args[1], args[2] if len(args) > 2 else None)
    else:
        run_loop()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
