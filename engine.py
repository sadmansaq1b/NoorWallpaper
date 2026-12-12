"""Noor Wallpaper: Windows engine.

    pythonw engine.py                   run the background loop (used by the Startup shortcut)
    python  engine.py -once             render today's wallpaper, set it, exit
    python  engine.py -preview DATE MOOD  render a preview PNG into previews/ (MOOD may be "-")

Config: config.json (next to this file). State: state.json (next to this file).
Rendered wallpapers, log and lock: %LOCALAPPDATA%\\NoorWallpaper\\
"""
from __future__ import annotations

import ctypes
import datetime as dt
import json
import logging
import os
import random
import sys
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "config.json"
STATE_PATH = ROOT / "state.json"
DATA_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "NoorWallpaper"
LOG_PATH = DATA_DIR / "engine.log"
LOCK_PATH = DATA_DIR / "engine.lock"

MOODS = ["anxious", "sad", "angry", "lonely", "unmotivated", "overwhelmed",
         "rizq", "grateful", "hopeful", "driven"]
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
KEEP_FILES = 3

DEFAULT_CONFIG = {
    "hijri_offset": -1,
    "text_side": "right",
    "backgrounds_dir": "backgrounds",
    "check_interval_minutes": 10,
    "mood_resets_daily": True,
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
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        _write_json(CONFIG_PATH, DEFAULT_CONFIG)
    cfg = dict(DEFAULT_CONFIG)
    cfg.update(_read_json(CONFIG_PATH, {}))
    return cfg


def load_state(cfg: dict | None = None, today: dt.date | None = None) -> dict:
    """Read state.json, applying the daily reset. mood_date is the day the
    state belongs to: on a new day shuffle goes back to 0 and, if
    mood_resets_daily, the mood is cleared."""
    cfg = cfg or load_config()
    today = today or dt.date.today()
    st = {"mood": None, "mood_date": None, "shuffle": 0, "last_rendered": None}
    st.update(_read_json(STATE_PATH, {}))
    if st.get("mood_date") != today.isoformat():
        if cfg["mood_resets_daily"]:
            st["mood"] = None
        st["shuffle"] = 0
        st["mood_date"] = today.isoformat()
    if st.get("mood") not in MOODS:
        st["mood"] = None
    return st


def save_state(st: dict):
    _write_json(STATE_PATH, st)


# ── backgrounds ──────────────────────────────────────────────────────
def list_backgrounds(cfg) -> list[Path]:
    d = Path(cfg["backgrounds_dir"])
    if not d.is_absolute():
        d = ROOT / d
    if not d.is_dir():
        return []
    return sorted(p for p in d.iterdir() if p.suffix.lower() in IMAGE_EXTS and p.is_file())


def choose_background(cfg, st, today: dt.date) -> Path | None:
    """One photo per day, seeded by the date, never the same as the previous
    day's photo. Remembered in state (bg, bg_date)."""
    files = list_backgrounds(cfg)
    if not files:
        return None
    by_name = {p.name: p for p in files}
    if st.get("bg_date") == today.isoformat() and st.get("bg") in by_name:
        return by_name[st["bg"]]
    pool = [p for p in files if p.name != st.get("bg")] or files
    pick = random.Random(f"bg|{today.isoformat()}").choice(pool)
    st["bg"], st["bg_date"] = pick.name, today.isoformat()
    return pick


# ── render + set ─────────────────────────────────────────────────────
def render_key(today, st, size) -> str:
    return f"{today.isoformat()}|{st.get('mood') or '-'}|{st.get('shuffle', 0)}|{st.get('bg') or '-'}|{size[0]}x{size[1]}"


def set_wallpaper(path: Path):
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
    try:
        img, sel = core.render_wallpaper(today, st["mood"], size, hijri_offset=int(cfg["hijri_offset"]),
                                         shuffle=int(st["shuffle"]), background=bg,
                                         text_side=cfg["text_side"])
    except Exception:
        if bg is None:
            raise
        log.exception("photo background %s failed; using generated background", bg)
        st["bg"] = None
        img, sel = core.render_wallpaper(today, st["mood"], size, hijri_offset=int(cfg["hijri_offset"]),
                                         shuffle=int(st["shuffle"]), background=None,
                                         text_side=cfg["text_side"])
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
             key, st["mood"], st["shuffle"], bg.name if bg else "generated",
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
        time.sleep(60)


def preview(date_s: str, mood: str | None):
    import wallpaper_core as core
    _dpi_aware()
    cfg = load_config()
    day = dt.date.fromisoformat(date_s)
    mood = None if mood in (None, "-", "none") else mood
    files = list_backgrounds(cfg)
    bg = random.Random(f"bg|{day.isoformat()}").choice(files) if files else None
    img, sel = core.render_wallpaper(day, mood, screen_size(), hijri_offset=int(cfg["hijri_offset"]),
                                     background=bg, text_side=cfg["text_side"])
    out_dir = ROOT / "previews"
    out_dir.mkdir(exist_ok=True)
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
