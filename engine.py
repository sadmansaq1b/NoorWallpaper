"""Noor Wallpaper: Windows engine.

    pythonw engine.py                   run the background loop (used by the Startup shortcut)
    python  engine.py -once             render today's wallpaper, set it, exit
    python  engine.py -preview DATE MOOD  render a preview PNG into previews/ (MOOD may be "-")
    python  engine.py -stop             ask a running engine to exit

Rendered wallpapers, log and lock: %LOCALAPPDATA%\\NoorWallpaper\\
config.json, state.json, saved/ and your own backgrounds/ are next to this file, or in that
same folder for the installed app, where updates don't touch them.

For tests: NOOR_DATA=<folder> replaces %LOCALAPPDATA%\\NoorWallpaper, NOOR_DRY_RUN=1 renders
without changing the desktop.
"""
from __future__ import annotations

import ctypes
import datetime as dt
import json
import logging
import os
import random
import re
import shutil
import sys
import time
import zlib
from logging.handlers import RotatingFileHandler
from pathlib import Path

VERSION = "1.2.0"
ROOT = Path(__file__).resolve().parent  # program files: read-only in the installed app
FROZEN = bool(getattr(sys, "frozen", False))  # True in the installed app
DATA_DIR = Path(os.environ.get("NOOR_DATA") or
                Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "NoorWallpaper")
HOME = DATA_DIR if FROZEN else ROOT  # the user's own files
CONFIG_PATH = HOME / "config.json"
STATE_PATH = HOME / "state.json"
LOG_PATH = DATA_DIR / "engine.log"
LOCK_PATH = DATA_DIR / "engine.lock"

MOODS = ["anxious", "sad", "angry", "lonely", "unmotivated", "overwhelmed",
         "rizq", "grateful", "hopeful", "driven"]
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
KEEP_FILES = 3
HISTORY = 1500  # ids of ayat and ahadith already shown, so 1000+ entries come round before repeats

DEFAULT_CONFIG = {
    "hijri_offset": -1,
    "text_side": "right",
    "backgrounds_dir": "backgrounds",
    "check_interval_minutes": 10,
    "mood_resets_daily": True,
    "photo_follows_mood": True,
    "soften_photos": True,
}

log = logging.getLogger("noor")


# ── setup ────────────────────────────────────────────────────────────
def setup_logging():
    if log.handlers:
        return
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    h = RotatingFileHandler(LOG_PATH, maxBytes=200_000, backupCount=1, encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%Y-%m-%d %H:%M:%S"))
    log.addHandler(h)
    log.setLevel(logging.INFO)


def _dpi_aware():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # per-monitor aware
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def screen_size() -> tuple[int, int]:
    u = ctypes.windll.user32
    w, h = u.GetSystemMetrics(0), u.GetSystemMetrics(1)
    return (w, h) if w > 0 and h > 0 else (1920, 1080)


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
    cfg.update(_read_json(CONFIG_PATH, {}))
    return cfg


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
        st["shuffle"] = st["photo"] = 0
        st["mood_date"] = today.isoformat()
    if st.get("mood") not in MOODS:
        st["mood"] = None
    return st


def save_state(st: dict):
    _write_json(STATE_PATH, st)


# ── backgrounds ──────────────────────────────────────────────────────
def backgrounds_dir(cfg) -> Path:
    d = Path(cfg["backgrounds_dir"])
    return d if d.is_absolute() else HOME / d


def background_roots(cfg) -> list[Path]:
    """The user's folder, plus the photos that come with the installed app."""
    return [backgrounds_dir(cfg)] + ([ROOT / "backgrounds"] if FROZEN else [])


def _images(d: Path) -> list[Path]:
    return sorted(p for p in d.iterdir() if p.suffix.lower() in IMAGE_EXTS and p.is_file()) if d.is_dir() else []


def list_backgrounds(cfg, mood: str | None = None) -> list[Path]:
    """backgrounds/<mood>/ when that mood has photos, else the photos directly in
    backgrounds/, else whatever is in any mood folder."""
    roots = background_roots(cfg)
    if mood and cfg["photo_follows_mood"]:
        files = [p for d in roots for p in _images(d / mood)]
        if files:
            return files
    return [p for d in roots for p in _images(d)] or [p for d in roots for m in MOODS for p in _images(d / m)]


def choose_background(cfg, st, today: dt.date) -> Path | None:
    """One photo per day and mood, seeded, skipping the ones used most recently.
    Remembered in state (bg, bg_for), so a re-render keeps the same photo."""
    mood = st.get("mood") if cfg["photo_follows_mood"] else None
    files = list_backgrounds(cfg, mood)
    if not files:
        return None
    by_name = {}
    for root in background_roots(cfg):
        for p in files:
            if p.is_relative_to(root):
                by_name.setdefault(p.relative_to(root).as_posix(), p)
    want = f"{today.isoformat()}|{mood or '-'}|{st.get('photo', 0)}"
    if st.get("bg_for") == want and st.get("bg") in by_name:
        return by_name[st["bg"]]
    recent = st.get("recent_bg") or ([st["bg"]] if st.get("bg") else [])
    used = [n for n in recent if n in by_name][-(len(by_name) * 2 // 3):] if len(by_name) > 1 else []
    pick = random.Random(f"bg|{want}").choice([n for n in by_name if n not in used])
    st["bg"], st["bg_for"] = pick, want
    st["recent_bg"] = ([n for n in recent if n != pick] + [pick])[-200:]
    return by_name[pick]


# ── what is on screen, and what was shown before ─────────────────────
def picks_key(today, st) -> str:
    return f"{today.isoformat()}|{st.get('mood') or '-'}|{st.get('shuffle', 0)}"


def seen_before(st, key) -> list[str]:
    """Ids shown before `key`, oldest first. Rendering the same key again therefore
    gives the same ayah and hadith."""
    out = []
    for k, ayah, hadith in st.get("history", []):
        if k == key:
            break
        out += [ayah, hadith]
    return out


def remember(st, key, sel):
    hist = st.get("history", [])
    if not any(h[0] == key for h in hist):
        hist.append([key, sel.ayah["id"], sel.hadith["id"]])
    st["history"] = hist[-HISTORY:]
    st["current"] = [sel.ayah["id"], sel.hadith["id"]]


def current_picks(st) -> tuple[dict, dict] | None:
    """The ayah and hadith on the wallpaper right now."""
    import wallpaper_core as core
    content = core.load_content()
    by_id = {x["id"]: x for k in ("ayat", "hadith") for x in content[k]}
    ids = st.get("current") or []
    return tuple(by_id[i] for i in ids) if len(ids) == 2 and all(i in by_id for i in ids) else None


def picks_text(ayah, hadith) -> str:
    by = f", {ayah['by']}" if ayah.get("by") else ""
    return (f"{ayah['arabic']}\n\n“{ayah['meaning']}”\n({ayah['ref']}{by})\n\n"
            f"{hadith['text']}\n({hadith['ref']})\n")


SUNNAH = {"Sahih al-Bukhari": "bukhari", "Sahih Muslim": "muslim", "Jami' at-Tirmidhi": "tirmidhi",
          "Sunan Abi Dawud": "abudawud", "Sunan Ibn Majah": "ibnmajah", "Sunan an-Nasa'i": "nasai"}


def source_urls(ayah, hadith) -> list[str]:
    """Pages where the ayah and the hadith can be read in full, with explanation."""
    s, a = re.search(r"(\d+):(\d+)", ayah["ref"]).groups()
    key = "english_saheeh" if ayah.get("by") == "Saheeh International" else "english_rwwad"
    urls = [f"https://quranenc.com/en/browse/{key}/{s}/{a}"]
    if hadith["id"].startswith("he"):
        urls.append(f"https://hadeethenc.com/en/browse/hadith/{hadith['id'][2:]}")
    else:
        m = re.match(r"(.+?) (\d+)", hadith["ref"])
        if m and m[1] in SUNNAH:
            urls.append(f"https://sunnah.com/{SUNNAH[m[1]]}:{m[2]}")
    return urls


def save_copy() -> Path:
    """Copy the current wallpaper into saved/, so it isn't cleaned up."""
    src = DATA_DIR / f"wallpaper_{dt.date.today().isoformat()}.png"
    out = HOME / "saved" / f"noor_{dt.datetime.now():%Y-%m-%d_%H%M%S}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, out)
    return out


# ── render + set ─────────────────────────────────────────────────────
def render_key(today, st, size) -> str:
    return f"{today.isoformat()}|{st.get('mood') or '-'}|{st.get('shuffle', 0)}|{st.get('bg') or '-'}|{size[0]}x{size[1]}"


def set_wallpaper(path: Path):
    if os.environ.get("NOOR_DRY_RUN"):
        return
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\Desktop", 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, "WallpaperStyle", 0, winreg.REG_SZ, "10")  # fill
        winreg.SetValueEx(k, "TileWallpaper", 0, winreg.REG_SZ, "0")
    SPI_SETDESKWALLPAPER, SPIF_UPDATE_SENDCHANGE = 20, 3
    ok = ctypes.windll.user32.SystemParametersInfoW(SPI_SETDESKWALLPAPER, 0, str(path), SPIF_UPDATE_SENDCHANGE)
    if not ok:
        raise ctypes.WinError()


def _cleanup_old():
    files = sorted(DATA_DIR.glob("wallpaper_*.png"))
    for p in files[:-KEEP_FILES]:
        try:
            p.unlink()
        except OSError:
            pass


def apply(force: bool = False) -> bool:
    """Render and set today's wallpaper if anything changed (or force).
    Safe to call from mood.pyw in-process. Returns True if it rendered."""
    import wallpaper_core as core
    setup_logging()
    _dpi_aware()
    cfg = load_config()
    today = dt.date.today()
    st = load_state(cfg, today)
    size = screen_size()
    bg = choose_background(cfg, st, today)
    key = render_key(today, st, size)
    out = DATA_DIR / f"wallpaper_{today.isoformat()}.png"
    if not force and st.get("last_rendered") == key and out.exists():
        save_state(st)  # persist any daily reset
        return False

    t0 = time.perf_counter()
    pkey = picks_key(today, st)
    opts = dict(hijri_offset=int(cfg["hijri_offset"]), shuffle=int(st["shuffle"]),
                text_side=cfg["text_side"], seen=seen_before(st, pkey),
                soft=bool(cfg["soften_photos"]))
    try:
        img, sel = core.render_wallpaper(today, st["mood"], size, background=bg, **opts)
    except Exception:
        if bg is None:
            raise
        log.exception("photo background %s failed; using generated background", bg)
        st["bg"] = None
        img, sel = core.render_wallpaper(today, st["mood"], size, background=None, **opts)
    remember(st, pkey, sel)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp.png")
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
    log.info("set %s  mood=%s shuffle=%s bg=%s  ayah=%s (%s)  hadith=%s (%s)  %.1fs",
             key, st["mood"], st["shuffle"], st["bg"] if bg else "generated",
             sel.ayah["ref"], sel.ayah_reason, sel.hadith["ref"], sel.hadith_reason,
             time.perf_counter() - t0)
    return True


# ── loop ─────────────────────────────────────────────────────────────
def _acquire_lock():
    import msvcrt
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    fh = open(LOCK_PATH, "a+")
    try:
        msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        fh.close()
        return None
    fh.seek(0); fh.truncate(); fh.write(str(os.getpid())); fh.flush()
    return fh  # held open (and locked) until the process exits


def _stop_event(create: bool):
    """Named Windows event that asks the running engine to exit. One per data folder."""
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateEventW.restype = k.OpenEventW.restype = ctypes.c_void_p
    name = f"Local\\NoorWallpaperStop-{zlib.crc32(str(DATA_DIR).lower().encode()):08x}"
    h = k.CreateEventW(None, True, False, name) if create else k.OpenEventW(0x0002, False, name)
    return k, ctypes.c_void_p(h) if h else None


def stop_running(timeout: float = 20) -> bool:
    """Ask the engine to exit and wait until it has. True if none is running afterwards."""
    k, h = _stop_event(create=False)
    if h:
        k.SetEvent(h)
        k.CloseHandle(h)
    end = time.time() + timeout
    while time.time() < end:
        lock = _acquire_lock()
        if lock:
            lock.close()
            return True
        if not h:  # an engine from before 1.2, which can't be asked
            return False
        time.sleep(0.2)
    return False


def _trim_memory():
    """After a render, drop the big image buffers and hand pages back to Windows."""
    import gc
    gc.collect()
    try:
        ctypes.windll.psapi.EmptyWorkingSet(ctypes.windll.kernel32.GetCurrentProcess())
    except Exception:
        pass


def run_loop():
    setup_logging()
    lock = _acquire_lock()
    if lock is None:
        log.info("another engine is already running; exiting")
        return
    log.info("engine started (pid %s)", os.getpid())
    k, stop = _stop_event(create=True)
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
        except Exception:
            log.exception("check failed")
            last_full = time.time()
        if stop is None:
            time.sleep(60)
        elif k.WaitForSingleObject(stop, 60_000) == 0:  # asked to exit
            log.info("engine stopped")
            return


def preview(date_s: str, mood: str | None):
    import wallpaper_core as core
    _dpi_aware()
    cfg = load_config()
    day = dt.date.fromisoformat(date_s)
    mood = None if mood in (None, "-", "none") else mood
    files = list_backgrounds(cfg, mood)
    bg = random.Random(f"bg|{day.isoformat()}").choice(files) if files else None
    img, sel = core.render_wallpaper(day, mood, screen_size(), hijri_offset=int(cfg["hijri_offset"]),
                                     background=bg, text_side=cfg["text_side"], soft=bool(cfg["soften_photos"]))
    out_dir = HOME / "previews"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"preview_{day}_{mood or 'none'}.png"
    img.save(out)
    print(out)
    print("hijri:", core.to_hijri(day, int(cfg["hijri_offset"])), "occasions:", sel.occasions)
    print("ayah:", sel.ayah["ref"], f"({sel.ayah_reason})", "| hadith:", sel.hadith["ref"], f"({sel.hadith_reason})")


def main(argv):
    args = list(argv)
    if args:
        args[0] = args[0].lstrip("-").lower()  # accept -once / --once
    if args and args[0] == "once":
        apply(force=True)
    elif args and args[0] == "stop":
        return 0 if stop_running() else 1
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
