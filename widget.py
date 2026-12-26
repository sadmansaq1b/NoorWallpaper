"""The time, next prayer and weather on the desktop: a small see-through window of its own, behind all others.

It is a process of its own (engine.py -widget), started by the engine and the Noor window while it is
on, so the engine stays small for those who don't use it. Changes in config.json show within a second.
"""
from __future__ import annotations

import datetime as dt
import os
import subprocess
import threading
import time

from PIL import Image, ImageDraw

import desktop
import engine
import wallpaper_core as core
from icons import icon

COLOURS = {"cream": (244, 240, 230), "gold": (227, 194, 124), "white": (255, 255, 255)}
SIZES = {"s": 0.78, "m": 1.0, "l": 1.3}
LOCK_PATH = engine.DATA_DIR / "widget.lock"
STOP_NAME = engine.DATA_DIR / "widget"  # its own "please stop" signal, apart from the engine's
SHADOW = (10, 16, 28)


def shows_weather(look) -> bool:
    return bool(look["weather"] and look["city"])


def shows_prayer(look) -> bool:
    return bool(look["prayer"] and look["city"])


def shows_fasting(look) -> bool:
    return bool(look["fasting"] != "off" and look["city"])


def clock(t: dt.datetime) -> str:
    t = t.astimezone()
    return f"{t:%H:%M}" if desktop.clock24() else f"{t:%I:%M %p}".lstrip("0")


def fasting_line(look, now: dt.datetime, hijri_offset: int) -> tuple[str, str] | None:
    """When sehri ends and when iftar is, on this computer's clock. In Ramadan only, unless it is on for every day."""
    import prayer
    found = prayer.fasting(now.astimezone(), look["city"]["lat"], look["city"]["lon"], look["method"],
                           hijri_offset if look["fasting"] == "ramadan" else None)
    return found and (clock(found[0]), clock(found[1]))


def prayer_line(look, now: dt.datetime) -> tuple[str, str] | None:
    """The next prayer: its name, then its time on this computer's clock and how long until then."""
    import prayer
    now = now.astimezone()
    found = prayer.next_prayer(now, look["city"]["lat"], look["city"]["lon"], look["method"], look["hanafi"])
    if not found:
        return None
    left = int((found[1] - now).total_seconds() + 59) // 60
    return found[0], f"{clock(found[1])}  ·  in " + (f"{left // 60} h {left % 60} min" if left >= 60 else f"{left} min")


def draw(look: dict, now: dt.datetime, hijri_offset: int, weather: dict | None, k: float, waiting=True) -> Image.Image:
    """The widget as an RGBA picture. k is 1 on a screen 1080 pixels high."""
    from weather import sky
    k *= SIZES.get(look["size"], 1)
    strong = COLOURS.get(look["colour"], COLOURS["cream"])
    f_time = core.font("Inter-Regular.ttf", round(82 * k))
    f_small = core.font("Inter-Regular.ttf", round(17 * k))
    f_temp = core.font("Inter-SemiBold.ttf", round(21 * k))
    d = ImageDraw.Draw(Image.new("L", (1, 1)))
    rows = []  # (height, [(kind, thing, font, alpha, width)])

    def text(s, f, alpha=255):
        return ("text", s, f, alpha, d.textlength(s, font=f))
    if look["time"]:
        s = f"{now:%H:%M}" if desktop.clock24() else f"{now:%I:%M}".lstrip("0")
        rows.append((94 * k, [text(s, f_time)]))
    dates = [f"{now:%a} {now.day} {now:%b}"] if look["date"] else []
    if look["hijri"]:
        y, m, day = core.to_hijri(now.date(), hijri_offset)
        dates.append(f"{day} {core.HIJRI_MONTHS[m - 1]} {y}")
    if dates:
        rows.append((30 * k, [text("  ·  ".join(dates), f_small, 225)]))
    if shows_prayer(look) and (line := prayer_line(look, now)):
        rows.append((36 * k, [text(line[0], f_temp), text("", f_small)[:4] + (10 * k,), text(line[1], f_small, 225)]))
    if shows_fasting(look) and (ends := fasting_line(look, now, hijri_offset)):
        gap = text("", f_small)[:4]
        rows.append((36 * k, [text("Sehri", f_small, 225), gap + (8 * k,), text(ends[0], f_temp), gap + (22 * k,),
                              text("Iftar", f_small, 225), gap + (8 * k,), text(ends[1], f_temp)]))
    if look["ramadan"]:
        from prayer import ramadan
        rows.append((30 * k, [text(ramadan(now.date(), hijri_offset), f_small, 225)]))
    if shows_weather(look):
        if weather:
            words, name = sky(weather["code"], weather["day"])
            c = weather["celsius"]
            temp = f"{round(c * 9 / 5 + 32 if look['fahrenheit'] else c)}°"
            px = round(26 * k)
            rows.append((36 * k, [("icon", name, px, 255, px + 9 * k), text(temp, f_temp),
                                  text("", f_small)[:4] + (10 * k,), text(f"{words}  ·  {look['city']['name']}", f_small, 225)]))
        else:
            rows.append((36 * k, [text("Getting the weather…" if waiting else "No recent weather", f_small, 225)]))
    pad_x, pad_y = 30 * k, 20 * k
    W = round(max((sum(p[4] for p in parts) for _, parts in rows), default=60 * k) + pad_x * 2)
    H = round(sum(h for h, _ in rows) + pad_y * 2)

    # A see-through back that still catches the mouse, so it can be moved by any part of it
    alpha = {"clear": 2, "glass": 120, "solid": 238}.get(look["back"], 120)
    mask = Image.new("L", (W * 3, H * 3))
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, W * 3 - 1, H * 3 - 1], 26 * k * 3, fill=alpha)
    out = Image.new("RGBA", (W, H), (13, 23, 41, 0))
    out.putalpha(mask.resize((W, H), Image.BOX))

    over = Image.new("RGBA", (W, H), (*strong, 0))
    pen, y = ImageDraw.Draw(over), pad_y
    for h, parts in rows:
        x = (W - sum(p[4] for p in parts)) / 2
        for kind, thing, f, a, w in parts:
            if kind == "icon":
                over.alpha_composite(icon(thing, f, strong), (round(x), round(y + (h - f) / 2)))
            elif thing:
                pen.text((x, y + h / 2), thing, font=f, fill=(*strong, a), anchor="lm")
            x += w
        y += h
    if look["back"] == "clear":  # a faint, wide shadow keeps the letters readable on a bright photo
        from PIL import ImageFilter
        shade = over.getchannel("A").filter(ImageFilter.GaussianBlur(9 * k)).point(lambda v: min(56, v))
        dark = Image.new("RGBA", (W, H), (*SHADOW, 0))
        dark.putalpha(shade)
        out.alpha_composite(dark)
    out.alpha_composite(over)
    return out


def corner(look, screen, size, text_side) -> tuple[int, int]:
    """Its top left corner. The place is kept as the middle, in parts of the screen, so it survives
    another resolution. At first it is across from the text."""
    try:
        cx, cy = (float(v) for v in look["place"])
    except (TypeError, ValueError):
        cx, cy = (0.24 if text_side == "right" else 0.76), 0.5
    return tuple(round(min(max(c * s - n / 2, 0), max(s - n, 0))) for c, s, n in zip((cx, cy), screen, size))


# ── process ──────────────────────────────────────────────────────────
def start(cfg=None):
    """Start it if it is on and not running yet. It stops by itself when it is turned off."""
    if not desktop.HAS_WIDGET or not (cfg or engine.load_config())["widget"]["on"]:
        return
    engine.DATA_DIR.mkdir(parents=True, exist_ok=True)
    lock = desktop.lock(LOCK_PATH)
    if not lock:
        return
    lock.close()
    subprocess.Popen(engine._command("-widget"), env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"),
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def stop(timeout: float = 10) -> bool:
    if not desktop.HAS_WIDGET or not LOCK_PATH.exists():
        return True
    end = time.time() + timeout
    while time.time() < end:
        desktop.ask_to_stop(STOP_NAME, LOCK_PATH)
        lock = desktop.lock(LOCK_PATH)
        if lock:
            lock.close()
            return True
        time.sleep(0.2)
    return False


class Weather:
    """Keeps the weather fresh in the background: about once an hour, sooner after a failure."""

    def __init__(self):
        self.next, self.city, self.busy, self.failed = 0.0, None, False, False

    def check(self, look):
        if not shows_weather(look):
            self.city = None
            return
        if look["city"] != self.city:
            import weather
            self.city, self.next, self.failed = look["city"], 0.0, False
            if now := weather.latest(self.city):
                self.next = now["at"] + 3600
        if self.busy or time.time() < self.next:
            return
        self.busy = True
        threading.Thread(target=self._work, args=(self.city,), daemon=True).start()

    def _work(self, city):
        import weather
        try:
            weather.refresh(city)
            self.next, self.failed = time.time() + 3600, False
        except Exception as e:  # offline, most likely: the last weather stays until it is too old
            engine.log.info("no weather: %s", e)
            self.next, self.failed = time.time() + 600, True
        self.busy = False


def run():
    engine.setup_logging()
    engine.DATA_DIR.mkdir(parents=True, exist_ok=True)
    lock = desktop.lock(LOCK_PATH)
    if lock is None:
        return
    import weather
    desktop.prepare()
    stopper = desktop.Stopper(STOP_NAME)
    window = desktop.Overlay()
    fetch = Weather()
    seen = {"config": None, "shown": None, "cfg": None, "size": (1, 1)}
    engine.log.info("widget started (pid %s)", os.getpid())

    def moved(x, y):
        sw, sh = desktop.screen_size()
        w, h = seen["size"]
        engine.change_config(widget={"place": [round((x + w / 2) / sw, 4), round((y + h / 2) / sh, 4)]})

    def tick():
        try:
            if stopper.wait(0):
                return window.close()
            stamp = engine.CONFIG_PATH.stat().st_mtime_ns if engine.CONFIG_PATH.exists() else 0
            if stamp != seen["config"] or seen["cfg"] is None:
                seen["cfg"], seen["config"] = engine.load_config(), stamp
            cfg = seen["cfg"]
            look = cfg["widget"]
            if not look["on"]:
                return window.close()
            fetch.check(look)
            now, screen = dt.datetime.now(), desktop.screen_size()
            sky = weather.latest(look["city"]) if shows_weather(look) else None
            key = (now.strftime("%Y-%m-%d %H:%M"), stamp, screen, sky and sky["at"], fetch.failed)
            if key != seen["shown"] and not window.dragging:
                first = seen["shown"] is None
                pic = draw(look, now, int(cfg["hijri_offset"]), sky, screen[1] / 1080, waiting=not fetch.failed)
                seen["size"], seen["shown"] = pic.size, key
                window.show(pic, corner(look, screen, pic.size, cfg["text_side"]))
                if first:
                    desktop.trim_memory()
        except Exception:
            engine.log.exception("widget")
        window.after(1000, tick)

    window.on_moved = moved
    window.on_open = lambda: subprocess.Popen(engine.window_command(), env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"))
    window.after(1, tick)
    window.loop()
    engine.log.info("widget stopped")
