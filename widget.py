"""The time, next prayer, weather and a dhikr counter on the desktop: letters straight on
the wallpaper, behind all windows, each piece set on one shared grid.

It is a process of its own (engine.py -widget), started by the engine and the Noor window while it is
on, so the engine stays small for those who don't use it. Changes in config.json show within a second.
"""
from __future__ import annotations

import datetime as dt
import os
import subprocess
import threading
import time

from PIL import Image, ImageChops, ImageDraw, ImageFilter

import desktop
import engine
import wallpaper_core as core

COLOURS = {"cream": (248, 243, 232), "gold": (232, 201, 134), "white": (255, 255, 255), "night": (24, 30, 46)}
SIZES = {"s": 0.8, "m": 1.0, "l": 1.25}
FONTS = {  # large figures, headings, small lines
    "elegant": ("DMSerifDisplay-Regular.ttf", "Inter-SemiBold.ttf", "Inter-Regular.ttf"),
    "classic": ("Marcellus-Regular.ttf", "Marcellus-Regular.ttf", "Marcellus-Regular.ttf"),
    "modern": ("Inter-Regular.ttf", "Inter-SemiBold.ttf", "Inter-Regular.ttf"),
    "airy": ("Poppins-ExtraLight.ttf", "Poppins-Light.ttf", "Poppins-Light.ttf"),
}
PIECES = ("clock", "hijri", "prayer", "fasting", "ramadan", "weather", "dhikr", "note")
SLOTS = tuple(row + column for row in "tmb" for column in "lcr")  # top, middle, bottom; left, centre, right
HOME_SLOTS = {"clock": "tl", "hijri": "tr", "prayer": "ml", "fasting": "ml", "ramadan": "tc", "weather": "bl",
              "dhikr": "br", "note": "bc"}
MARGIN, GAP = 64, 30  # on a screen 1080 pixels high: around the edges, and between two in one place
LOCK_PATH = engine.DATA_DIR / "widget.lock"
STOP_NAME = engine.DATA_DIR / "widget"  # its own "please stop" signal, apart from the engine's


def shows_weather(look) -> bool:
    return bool(look["weather"] and look["city"])


def shows_prayer(look) -> bool:
    return bool(look["prayer"] and look["city"])


def shows_fasting(look) -> bool:
    return bool(look["fasting"] != "off" and look["city"])


def pieces(look) -> list[str]:
    """The ones that are on."""
    on = {"clock": look["time"] or look["date"], "hijri": look["hijri"], "prayer": shows_prayer(look),
          "fasting": shows_fasting(look), "ramadan": look["ramadan"], "weather": shows_weather(look),
          "dhikr": look["dhikr"], "note": look["note_on"] and look["note"].strip()}
    return [p for p in PIECES if on[p]]


def clock24(look) -> bool:
    """As the computer's clock, unless 12 or 24 hours was chosen."""
    return desktop.clock24() if look["hours"] not in ("12", "24") else look["hours"] == "24"


def clock(t: dt.datetime, h24: bool) -> str:
    t = t.astimezone()
    return f"{t:%H:%M}" if h24 else f"{t:%I:%M %p}".lstrip("0")


# ── dhikr: "Subhanallah thirty-three times, Al-hamdulillah thirty-three times, and Allahu Akbar thirty-four times"
# after every prescribed prayer (Sahih Muslim 596, HadeethEnc.com 6259) ──
DHIKR = (("Subhanallah", 33), ("Al-hamdulillah", 33), ("Allahu Akbar", 34))
DHIKR_PATH = engine.DATA_DIR / "dhikr.json"


def dhikr_state(today: dt.date | None = None) -> dict:
    """Which of the three it is at, how many so far, and how many times all three were finished today."""
    today = (today or dt.date.today()).isoformat()
    st = engine._read_json(DHIKR_PATH, {})
    if not isinstance(st, dict) or st.get("day") != today or st.get("step") not in (0, 1, 2):
        return {"day": today, "step": 0, "count": 0, "rounds": 0}
    return st


def count_dhikr(st: dict) -> dict:
    """One more. After the last of one, the next one begins."""
    st = {**st, "count": st["count"] + 1}
    if st["count"] >= DHIKR[st["step"]][1]:
        st = {**st, "count": 0, "step": (st["step"] + 1) % 3, "rounds": st["rounds"] + (st["step"] == 2)}
    engine._write_json(DHIKR_PATH, st)
    return st


def fasting_line(look, now: dt.datetime, hijri_offset: int) -> tuple[str, str] | None:
    """When sehri ends and when iftar is, on this computer's clock. In Ramadan only, unless it is on for every day."""
    import prayer
    found = prayer.fasting(now.astimezone(), look["city"]["lat"], look["city"]["lon"], look["method"],
                           hijri_offset if look["fasting"] == "ramadan" else None)
    return found and tuple(clock(t, clock24(look)) for t in found)


def lines_of(piece: str, look, now: dt.datetime, hijri_offset: int, weather: dict | None, waiting=True, dhikr=None) -> list[tuple]:
    """What a piece says: (text, "huge" "large" "head" "line" or "small")."""
    import prayer
    h24 = clock24(look)
    if piece == "clock":
        out = [(f"{now:%H:%M}" if h24 else f"{now:%I:%M}".lstrip("0"), "huge")] if look["time"] else []
        return out + ([(f"{now:%A}, {now.day} {now:%B}", "line" if out else "head")] if look["date"] else [])
    if piece == "hijri":
        y, m, day = core.to_hijri(now.date(), hijri_offset)
        return [(f"{day} {core.HIJRI_MONTHS[m - 1]} {y}", "head")]
    if piece == "prayer":
        here = now.astimezone()
        found = prayer.next_prayer(here, look["city"]["lat"], look["city"]["lon"], look["method"], look["hanafi"])
        if not found:
            return []
        left = int((found[1] - here).total_seconds() + 59) // 60
        return [(f"{found[0]} {clock(found[1], h24)}", "head"), ("in " + (f"{left // 60} h {left % 60} min" if left >= 60 else f"{left} min"), "small")]
    if piece == "fasting":
        ends = fasting_line(look, now, hijri_offset)
        return [(f"Iftar {ends[1]}", "head"), (f"Sehri ends {ends[0]}", "small")] if ends else []
    if piece == "ramadan":
        number, word, rest = prayer.ramadan(now.date(), hijri_offset).partition(" to ")
        return [(number, "head")] + ([(word.strip() + " " + rest, "small")] if rest else [])
    if piece == "weather":
        from weather import sky
        if not weather:
            return [("Getting the weather…" if waiting else "No recent weather", "small")]
        c = weather["celsius"]
        return [(f"{round(c * 9 / 5 + 32 if look['fahrenheit'] else c)}°", "large"), (sky(weather["code"], weather["day"])[0], "line"),
                (look["city"]["name"], "small")]
    if piece == "dhikr":
        st = dhikr or dhikr_state(now.date())
        name, most = DHIKR[st["step"]]
        return [(f"{st['count']} of {most}", "head"), (name, "line")] + ([(f"{st['rounds']} done today", "small")] if st["rounds"] else [])
    return [(look["note"].strip(), "line")]


KINDS = {"huge": (0, 92, 26), "large": (0, 66, 20), "head": (1, 25, 13), "line": (2, 20, 12), "small": (2, 15.5, 10)}


def draw(lines: list[tuple], look, k: float, side="l", colour=None, haze=.6) -> tuple[Image.Image, tuple]:
    """The lines as an RGBA picture, and where the letters themselves are in it: (left, top, right, bottom).
    side is "l", "c" or "r". Every line is set by its visible edge, not by the empty space fonts keep
    around letters, so that pieces above each other line up exactly. k is 1 on a screen 1080 pixels high.
    haze is how much help the letters need from what is behind them, from 0 to 1."""
    k *= SIZES.get(look["size"], 1)
    strong = colour or COLOURS.get(look["colour"]) or COLOURS["cream"]
    files = FONTS.get(look["font"], FONTS["elegant"])
    done = []  # (mask of the letters, space above it, alpha)
    for i, (text, kind) in enumerate(lines):
        which, size, space = KINDS[kind]
        bangla = any("\u0980" <= ch <= "\u09ff" for ch in text)
        f = core.arfont("TiroBangla-Regular.ttf", round(size * k * 1.1)) if bangla else core.font(files[which], max(6, round(size * k)))
        big = Image.new("L", (round((f.width(text) if bangla else f.getlength(text)) + size * k * 2), round(size * k * 3)))
        if bangla:
            layer = Image.new("RGBA", big.size, (255, 255, 255, 0))
            f.draw(layer, size * k, size * k * .6, text, (255, 255, 255, 255))
            big = layer.getchannel("A")
        else:
            ImageDraw.Draw(big).text((size * k, size * k * 2), text, font=f, fill=255, anchor="ls")
        box = big.getbbox() or (0, 0, 1, 1)
        # The height is that of the capitals and figures, the same for every text in this size
        top, base = (box[1], box[3]) if bangla else (round(size * k * 2 + f.getbbox("H0", anchor="ls")[1]), round(size * k * 2))
        done.append((big.crop((box[0], 0, box[2], big.height)), top, base, space * k if i else 0, 255 if kind != "small" else 215))
    pad = round(22 * k)
    wide = max(m.width for m, *_ in done)
    tall = sum(base - top + space for _, top, base, space, _ in done)
    out = Image.new("RGBA", (wide + pad * 2, round(tall) + pad * 2), (*strong, 0))
    letters, y = Image.new("L", out.size), float(pad)
    for mask, top, base, space, alpha in done:
        y += space
        x = pad + {"l": 0, "c": (wide - mask.width) / 2, "r": wide - mask.width}[side]
        part = Image.new("L", out.size)
        part.paste(mask, (round(x), round(y) - top))
        letters = ImageChops.lighter(letters, part.point(lambda v, a=alpha: v * a // 255))
        y += base - top
    # Dark letters stand on the photo as it is. Light ones get a faint, wide haze where their colour isn't enough
    if sum(strong) < 300:
        haze = 0
    shade = letters.filter(ImageFilter.GaussianBlur(9 * k)).point(lambda v: 1 + min(round(42 * haze), round(v * .5 * haze)))
    out = Image.new("RGBA", out.size, (*((8, 12, 22) if haze else (128, 128, 128)), 0))
    out.putalpha(shade)  # never quite 0, so that the whole piece can be taken with the mouse
    over = Image.new("RGBA", out.size, (*strong, 0))
    over.putalpha(letters)
    out.alpha_composite(over)
    return out, (pad, pad, pad + wide, pad + round(tall))


def slot_of(look, piece) -> str:
    slot = (look["slots"] or {}).get(piece)
    return slot if slot in SLOTS else HOME_SLOTS[piece]


def order(look) -> list[str]:
    """The pieces that are on, in the order in which those in one place are stacked."""
    kept = [p for p in look["slots"] or {} if p in PIECES]
    return [p for p in kept + [p for p in PIECES if p not in kept] if p in pieces(look)]


def room(text_box, area) -> tuple[float, float]:
    """The part of the screen the grid is on, from left to right: all of it, or beside the text."""
    l, _, r, _ = area
    if text_box:
        gap = (r - l) * 0.012
        x0, _, x1, _ = text_box
        if (x0 + x1) / 2 > (l + r) / 2 + (r - l) * .08:
            r = x0 - gap
        elif (x0 + x1) / 2 < (l + r) / 2 - (r - l) * .08:
            l = x1 + gap
    return l, r


def arrange(sizes: dict[str, tuple], look, area, k, text_box=None) -> dict[str, tuple[int, int]]:
    """The top left corner of the letters of each piece. sizes: how wide and tall its letters are.
    area is the screen without the taskbar and text_box where the wallpaper's own text is, both as
    (left, top, right, bottom) in pixels."""
    left, right = room(text_box, area)
    m, gap = MARGIN * k, GAP * k * SIZES.get(look["size"], 1)
    top, bottom = area[1] + m, area[3] - m
    left, right = left + m, right - m
    stacks: dict[str, list] = {s: [] for s in SLOTS}
    for p in order(look):
        if p in sizes:
            stacks[slot_of(look, p)].append(p)

    def height(names):
        return sum(sizes[p][1] for p in names) + gap * (len(names) - 1)
    if text_box and room(text_box, area) == (area[0], area[2]):  # text in the middle: keep the middle column off it
        for slot, to, space in (("mc", "bc", 0), ("tc", "tl", text_box[1] - m / 2 - top), ("bc", "bl", bottom - text_box[3] - m / 2)):
            if stacks[slot] and height(stacks[slot]) > space:
                stacks[to] += stacks[slot]
                stacks[slot] = []
    out = {}
    for slot, names in stacks.items():
        if not names:
            continue
        y = {"t": top, "m": (top + bottom - height(names)) / 2, "b": bottom - height(names)}[slot[0]]
        for p in names:
            w, h = sizes[p]
            out[p] = (round({"l": left, "c": (left + right - w) / 2, "r": right - w}[slot[1]]), round(y))
            y += h + gap
    return out


def nearest(box, area, k, text_box=None) -> str:
    """The place on the grid nearest to letters with this (left, top, right, bottom)."""
    left, right = room(text_box, area)
    m = MARGIN * k
    x0, y0, x1, y1 = box
    column = min("lcr", key=lambda c: abs({"l": left + m - x0, "c": (left + right - x0 - x1) / 2, "r": right - m - x1}[c]))
    row = min("tmb", key=lambda r: abs({"t": area[1] + m - y0, "m": (area[1] + area[3] - y0 - y1) / 2, "b": area[3] - m - y1}[r]))
    return row + column


def move(look, piece: str, slot: str, above: str | None = None) -> dict:
    """slots for config.json with this piece in this place, above another one or below all that are there."""
    slots = {p: slot_of(look, p) for p in order(look)} | {p: s for p, s in (look["slots"] or {}).items() if p in PIECES and p not in order(look)}
    slots.pop(piece, None)
    out = {}
    for p, s in slots.items():
        if p == above:
            out[piece] = slot
        out[p] = s
    out.setdefault(piece, slot)
    return out


def above_which(scene, look, piece: str, slot: str, y: float) -> str | None:
    """The first piece already in that place whose middle is below y."""
    for p in order(look):
        if p != piece and p in scene.pictures and slot_of(look, p) == slot:
            pic, (_, top) = scene.pictures[p]
            if top + pic.height / 2 > y:
                return p
    return None


class Scene:
    """Everything needed to draw the pieces for one screen, or a small copy of it."""

    def __init__(self, look, now, hijri_offset, screen, area, k, weather=None, waiting=True, dhikr=None, text_box=None, behind=None,
                 zoom=1.0):
        self.look, self.area, self.k = look, area, k
        self.text_box = text_box and tuple(v * n for v, n in zip(text_box, screen * 2))
        self.lines = {p: lines_of(p, look, now, hijri_offset, weather, waiting, dhikr) for p in pieces(look)}
        self.lines = {p: x for p, x in self.lines.items() if x}
        sizes = {}
        for p, x in self.lines.items():
            _, box = draw(x, look, k * zoom, "l", COLOURS["cream"])
            sizes[p] = (box[2] - box[0], box[3] - box[1])
        self.places = arrange(sizes, look, area, k, self.text_box)
        self.pictures, self.boxes = {}, {}
        colours = self.colours(behind, screen, sizes) if look["colour"] == "auto" and behind else {}
        for p, (x, y) in self.places.items():
            w, h = sizes[p]
            colour, haze = colours.get(p, (None, .6))
            side = self.side(x, w)
            pic, box = draw(self.lines[p], look, k * zoom, side, colour, haze)
            self.boxes[p] = box
            self.pictures[p] = (pic, (x - box[0], y - box[1]))

    def colours(self, behind, screen, sizes) -> dict[str, tuple]:
        """Cream or a deep blue for each piece, by what is behind it. All get the one that suits most of them,
        except where the other stands out clearly better. With it, how much haze it needs."""
        light, dark, found = COLOURS["cream"], COLOURS["night"], {}
        for p, (x, y) in self.places.items():
            r = [v * n / s for v, n, s in zip((x, y, x + sizes[p][0], y + sizes[p][1]), behind.size * 2, screen * 2)]
            part = behind.crop((max(0, int(r[0])), max(0, int(r[1])), int(r[2]) + 1, int(r[3]) + 1)).convert("RGB").resize((12, 6), Image.BOX)
            data = part.tobytes()
            levels = sorted(core.luminance(data[i:i + 3]) for i in range(0, len(data), 3))
            found[p] = (core.contrast(core.luminance(light), levels[-8]), core.contrast(core.luminance(dark), levels[7]))
        main = sum(d for _, d in found.values()) > sum(c for c, _ in found.values())
        out = {}
        for p, (c, d) in found.items():
            deep = not (c > 1.3 * d and d < 4.5) if main else d > 1.3 * c and c < 4.5
            out[p] = (dark, max(0, min(1, (5 - d) / 3))) if deep else (light, max(0, min(1, (5 - c) / 3)))
        return out

    def slot_at(self, piece, x, y) -> str:
        """The place nearest to this piece if the corner of its picture is at x, y."""
        l, t, r, b = self.boxes[piece]
        return nearest((x + l, y + t, x + r, y + b), self.area, self.k, self.text_box)

    def dropped(self, look, piece, x, y) -> dict:
        """slots for config.json after it was let go of there."""
        slot = self.slot_at(piece, x, y)
        return move(look, piece, slot, above_which(self, look, piece, slot, y + self.pictures[piece][0].height / 2))

    def side(self, x, w):
        """Letters lean to the edge that they stand on."""
        left, right = room(self.text_box, self.area)
        at = {"l": left + MARGIN * self.k, "r": right - MARGIN * self.k - w}
        return next((s for s, edge in at.items() if abs(edge - x) <= 1), "c")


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
    host = desktop.widget_host()
    windows: dict = {}  # by piece
    fetch = Weather()
    seen = {"config": None, "cfg": None, "shown": None, "trimmed": False, "image": None, "behind": None, "box": None, "scene": None}
    engine.log.info("widget started (pid %s)", os.getpid())

    def open_piece(name):
        w = desktop.Overlay(host)
        w.picture = (1, 1)

        def moved(x, y):
            """Let go of it: it goes to the nearest place on the grid, above the piece it was dropped on."""
            scene, look = seen["scene"], engine.load_config()["widget"]
            engine.change_config(widget={"slots": scene.dropped(look, name, x, y)})
            seen["shown"] = None
            tick(again=False)

        def count():
            count_dhikr(dhikr_state())
            show()
        w.on_moved = moved
        if name == "dhikr":
            w.on_click = count
        else:
            w.on_open = lambda: subprocess.Popen(engine.window_command(), env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"))
        return w

    def show():
        cfg = seen["cfg"]
        look = cfg["widget"]
        now, screen, area = dt.datetime.now(), desktop.screen_size(), desktop.work_area()
        sky = weather.latest(look["city"]) if shows_weather(look) else None
        st = dhikr_state(now.date()) if look["dhikr"] else None
        image = engine.current_image()
        made = image and image.stat().st_mtime_ns
        key = (now.strftime("%Y-%m-%d %H:%M"), seen["config"], screen, area, sky and sky["at"], fetch.failed, made, str(st))
        if key == seen["shown"] or any(w.dragging for w in windows.values()):
            return
        if made != seen["image"]:
            try:
                with Image.open(image) as im:
                    seen["behind"] = im.convert("RGB").resize((192, 108), Image.BOX)
            except (OSError, AttributeError):
                seen["behind"] = None
            seen["box"], seen["image"] = engine._read_json(engine.STATE_PATH, {}).get("text_box"), made
        scene = seen["scene"] = Scene(look, now, int(cfg["hijri_offset"]), screen, area, screen[1] / 1080, sky, not fetch.failed, st,
                                      seen["box"], seen["behind"])
        for name in [n for n in windows if n not in scene.pictures]:
            windows.pop(name).close()
        for name, (pic, at) in scene.pictures.items():
            w = windows.get(name) or windows.setdefault(name, open_piece(name))
            w.picture = pic.size
            w.show(pic, at)
        seen["shown"] = key

    def tick(again=True):
        try:
            if stopper.wait(0):
                return host.destroy()
            stamp = engine.CONFIG_PATH.stat().st_mtime_ns if engine.CONFIG_PATH.exists() else 0
            if stamp != seen["config"] or seen["cfg"] is None:
                seen["cfg"], seen["config"] = engine.load_config(), stamp
            if not seen["cfg"]["widget"]["on"]:
                return host.destroy()
            fetch.check(seen["cfg"]["widget"])
            show()
            if not seen["trimmed"]:
                seen["trimmed"] = True
                desktop.trim_memory()
        except Exception:
            engine.log.exception("widget")
        if again:
            host.after(1000, tick)

    host.after(1, tick)
    host.mainloop()
    engine.log.info("widget stopped")
