"""Noor al-Qalb: the window. Today (moods), Wallpapers, Widgets and Settings. Every change shows on the
wallpaper at once. Plain Tk, with rounded shapes and icons drawn by Pillow. Pages are laid out for the
size the window has, and again when that changes."""
from __future__ import annotations

import datetime as dt
import queue
import random
import sys
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog

from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps, ImageTk

import desktop
import engine
import library
from icons import icon

ROOT = Path(__file__).resolve().parent

THEMES = {  # window, side, card, card under the mouse, line, text, quiet text
    "night": ("#0d1729", "#0a1220", "#17243c", "#21314f", "#2a3b5c", "#f4f0e6", "#9aa3b2"),
    "forest": ("#0f1f1b", "#0b1815", "#19312b", "#23423a", "#2d4f46", "#f3f0e4", "#9db0a7"),
    "day": ("#f8f4eb", "#efe9dc", "#ffffff", "#efe8d9", "#ddd3c0", "#1c2740", "#6a7183"),
}
THEME_NAMES = {"night": "Night", "forest": "Forest", "day": "Day"}
ACCENTS = {  # and the same under the mouse, both on a dark window and on a light one
    "gold": ("#d8b670", "#e6c98a", "#8f6a22", "#a57d31"),
    "sage": ("#a3c4a4", "#b7d4b8", "#4c7552", "#5b8761"),
    "sky": ("#9cbde0", "#b2cdea", "#37628f", "#4675a5"),
    "rose": ("#e0adab", "#ebc1bf", "#9b5553", "#b06664"),
}
ACCENT_NAMES = {"gold": "Gold", "sage": "Sage", "sky": "Sky", "rose": "Rose"}
RED = "#e08a8a"
CREAM, INK = "#f8f3e8", "#0d1729"  # letters on photos, and what is behind them


def use_colours(theme: str, accent: str):
    global NIGHT, SIDE, CARD, HOVER, LINE, TEXT, MUTED, GOLD, GOLD_HOVER, ON
    NIGHT, SIDE, CARD, HOVER, LINE, TEXT, MUTED = THEMES.get(theme) or THEMES["night"]
    colours = ACCENTS.get(accent) or ACCENTS["gold"]
    GOLD, GOLD_HOVER = colours[2:] if theme == "day" else colours[:2]
    ON = "#ffffff" if theme == "day" else INK  # letters on gold


use_colours("night", "gold")

LABELS = {
    "anxious": "Anxious", "sad": "Sad", "angry": "Angry", "lonely": "Lonely",
    "unmotivated": "Unmotivated", "overwhelmed": "Overwhelmed",
    "rizq": "Worried about rizq", "grateful": "Grateful", "hopeful": "Hopeful", "driven": "Driven",
}


def _curve(*p, steps=24):
    """Points along cubic curves: the first point, then three for each curve."""
    out = [p[0]]
    for a, b, c, d in ((p[i], *p[i + 1:i + 4]) for i in range(0, len(p) - 1, 3)):
        out += [tuple((1 - t) ** 3 * a[n] + 3 * (1 - t) ** 2 * t * b[n] + 3 * (1 - t) * t * t * c[n] + t ** 3 * d[n] for n in (0, 1))
                for t in (i / steps for i in range(1, steps + 1))]
    return out


SIGN = (  # the letter and the diamond of docs/logo.svg, in a square of 120
    [(14.43, 45.02), (14.43, 85.02), (25.57, 74.98), (25.57, 34.98)],
    _curve((14.43, 61.02), (16.97, 56.44), (20.42, 52.31), (24.16, 49.08)) + _curve((35.30, 39.04), (31.57, 42.27), (28.12, 46.40), (25.57, 50.98)),
    _curve((23.11, 50.02), (34.22, 39.75), (48.43, 37.32), (48.43, 55.02), (48.43, 91.02), (86.67, 104.61), (102.50, 57.70))
    + _curve((99.50, 56.30), (81.33, 91.39), (59.57, 80.98), (59.57, 44.98), (59.57, 27.28), (45.36, 29.72), (34.25, 39.98)),
    [(78, 36.5), (87.5, 46), (78, 55.5), (68.5, 46)],
)
DOTS = {"blue": "#5b8fc7", "teal": "#3f9f9b", "green": "#64985f", "gold": "#dcab4c", "rose": "#e09aa2", "violet": "#8f78bf",
        "grey": "#a5aab2"}
FEELS = {"quiet": "Quiet", "bright": "Bright", "dark": "Dark", "nature": "Nature", "mosques": "Mosques"}
FONTS = [ROOT / "fonts" / f for f in (
    "CormorantGaramond-Medium.ttf", "Inter-Regular.ttf", "Inter-SemiBold.ttf", "TiroBangla-Regular.ttf",  # the last for the word বাংলা
    "DMSerifDisplay-Regular.ttf", "Marcellus-Regular.ttf", "Poppins-ExtraLight.ttf")]
SIDE_W, PAD, TOP, BOTTOM = 184, 32, 26, 36
WIDTH, HEIGHT = 1180, 760
LEAST = 1000, 680
PARENTS = {"preview": "wallpapers", "times": "widget", "city": "widget", "note": "widget", "leave": "settings"}
SITE = "https://sif8.com"
REPO = "https://github.com/sadmansaq1b/noor-al-qalb"


def rgb(colour: str) -> tuple[int, int, int]:
    return tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5))


class App:
    def __init__(self):
        desktop.prepare()
        desktop.load_fonts(FONTS)  # for this process only, nothing is installed
        self.cfg = engine.load_config()
        use_colours(self.cfg["theme"], self.cfg["accent"])
        self.root = root = tk.Tk(className="noor-al-qalb")
        root.withdraw()
        # sizes are in 96 dpi pixels times k; on a small screen everything is made smaller
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        self.k = min(max(1.0, root.winfo_fpixels("1i") / 96), (sh - 90) / LEAST[1], sw / LEAST[0])
        root.title("Noor al-Qalb")
        try:
            if sys.platform == "win32":
                root.iconbitmap(default=str(ROOT / "packaging" / "noor.ico"))
            elif sys.platform != "darwin":  # a Mac app takes its icon from the bundle
                self.icon = tk.PhotoImage(file=str(ROOT / "packaging" / "noor.png"))
                root.iconphoto(True, self.icon)
        except tk.TclError:
            pass
        least = [self.px(n) for n in LEAST]
        saved = self.cfg["window"] if isinstance(self.cfg["window"], dict) else {}
        try:
            W, H = int(saved["w"]), int(saved["h"])
        except (KeyError, TypeError, ValueError):
            W, H = self.px(WIDTH), self.px(HEIGHT)
        W, H = max(least[0], min(W, sw - 20)), max(least[1], min(H, sh - 90))
        root.minsize(*least)
        root.geometry(f"{W}x{H}+{(sw - W) // 2}+{max(0, (sh - H) // 2 - 20)}")
        self.size = (W, H)
        for key in ("Escape", "Left", "Right", "Return"):
            root.bind(f"<{key}>", lambda e, k=key: self.press(k))
        root.bind("<F11>", lambda e: root.attributes("-fullscreen", not root.attributes("-fullscreen")))
        root.protocol("WM_DELETE_WINDOW", self.close)
        from tkinter import font as tkfont
        self.measured, self.tkfont = {}, tkfont
        fams = tkfont.families(root)
        self.serif = next((f for f in fams if f.startswith("Cormorant Garamond")), "Georgia")
        self.sans = "Inter" if "Inter" in fams else "Segoe UI"
        self.bold = "Inter SemiBold" if "Inter SemiBold" in fams else self.sans
        self.samples = {"elegant": "DM Serif Display", "classic": "Marcellus", "modern": self.sans, "airy": "Poppins ExtraLight"}

        self.busy = False
        self.images = {}  # drawn shapes and icons, by what they are
        self.photos = {}  # small copies of photos, by file, time and size
        self.q: queue.Queue = queue.Queue()
        self.hide = self.later = None
        self.turn = 0  # goes up with every page, so late work for an old one is dropped
        self.weather_asked = None
        self.view, self.query, self.place, self.tab = "both", "", 0, "wallpaper"
        self.filters, self.order = {}, "new"  # what narrows the wallpapers down, and how they are sorted
        self.list: list[Path] = []  # the wallpapers that a preview goes through
        self.hero = (None, None, None, None)  # what the last drawn one shows, the picture, a tiny one, and where its text is
        self.full = None
        self.body = None
        self.build()
        self.go("today")
        self.appear(bool(saved.get("max")))
        root.bind("<Configure>", self.resized)
        root.after(60, lambda: self.resized(None))  # it may have been maximised before that
        root.after(100, self._poll)
        root.after(1000, self._look_again)

    def appear(self, maximised):
        root = self.root
        root.deiconify()
        if maximised:
            self.maximise()
        root.update_idletasks()
        desktop.style_window(root, dark=self.cfg["theme"] != "day")
        root.lift()
        root.attributes("-topmost", True)
        root.after(300, lambda: root.attributes("-topmost", False))
        root.focus_force()

    def maximise(self):
        try:
            self.root.state("zoomed")
        except tk.TclError:  # X11
            self.root.attributes("-zoomed", True)

    def is_maximised(self) -> bool:
        try:
            return self.root.state() == "zoomed" or bool(sys.platform == "linux" and self.root.attributes("-zoomed"))
        except tk.TclError:
            return False

    def close(self):
        big = self.is_maximised() or bool(self.root.attributes("-fullscreen"))
        old = self.cfg["window"] if isinstance(self.cfg["window"], dict) else {}
        now = {**old, "max": True} if big else {"w": self.size[0], "h": self.size[1], "max": False}
        try:
            if now != old and (old or big or self.size != (self.px(WIDTH), self.px(HEIGHT))):
                engine.change_config(window=now)
        except OSError:
            pass
        self.root.destroy()

    def resized(self, e):
        now = (self.root.winfo_width(), self.root.winfo_height())
        if e and e.widget is not self.root or now == self.size or now[0] < 50:
            return
        self.size = now
        if self.later:
            self.root.after_cancel(self.later)

        def fit():
            self.later = None
            self.photos.clear()
            self.again()
        self.later = self.root.after(120, fit)

    def press(self, key):
        if self.full:
            return
        if key in self.keys:
            self.keys[key]()
        elif key == "Escape":
            self.close()

    def build(self):
        """The frame around the pages, in the colours that were chosen."""
        root = self.root
        for w in root.winfo_children():
            w.destroy()
        self.body = None
        self.images.clear()
        self.photos.clear()
        self.hero = (None, None, None, None)
        root.configure(bg=NIGHT)
        side = tk.Frame(root, bg=SIDE, width=self.px(SIDE_W))
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        logo = Image.open(ROOT / "packaging" / "noor.png").convert("RGBA").resize((self.px(46),) * 2, Image.LANCZOS)
        self.logo = ImageTk.PhotoImage(Image.alpha_composite(Image.new("RGBA", logo.size, SIDE), logo).convert("RGB"))
        head = tk.Frame(side, bg=SIDE)
        head.pack(anchor="w", padx=self.px(16), pady=(self.px(22), self.px(26)))
        tk.Label(head, image=self.logo, bg=SIDE).pack(side="left")
        self.label(head, "Noor", 28, font=self.serif, bg=SIDE).pack(side="left", padx=(self.px(8), 0))
        self.nav = tk.Frame(side, bg=SIDE)
        self.nav.pack()
        self.main = tk.Frame(root, bg=NIGHT)
        self.main.pack(side="left", fill="both", expand=True)
        self.main.pack_propagate(False)
        self.status = self.label(self.main, "", 13, MUTED)
        self.status.pack(side="bottom", pady=(0, self.px(10)))

    # ── small parts ──
    def px(self, n) -> int:
        return round(n * self.k)

    @property
    def wide(self) -> float:
        return self.size[0] / self.k - SIDE_W - 2 * PAD

    @property
    def tall(self) -> float:
        return self.size[1] / self.k - TOP - BOTTOM

    def font(self, size, family=None):
        return (family or self.sans, -self.px(size))  # negative: in pixels, the same on every system

    def measure(self, text, size, family=None) -> float:
        """How wide it is, in our own units."""
        key = self.font(size, family)
        if key not in self.measured:
            self.measured[key] = self.tkfont.Font(root=self.root, font=key)
        return self.measured[key].measure(text) / self.k

    def label(self, parent, text, size, fg=None, font=None, bg=None, **kw):
        return tk.Label(parent, text=text, bg=bg or NIGHT, fg=fg or TEXT, font=self.font(size, font), bd=0, padx=0, pady=0, **kw)

    def _round(self, im, radius, behind):
        mask = Image.new("L", (im.width * 3, im.height * 3))
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, im.width * 3 - 1, im.height * 3 - 1], self.px(radius) * 3, fill=255)
        return Image.composite(im, Image.new("RGB", im.size, behind), mask.resize(im.size, Image.BOX))

    def shape(self, w, h, fill, outline=None, behind=None, radius=12, pic=None, pic_colour=None):
        """A rounded box, w by h real pixels, perhaps with an icon at its left."""
        key = (w, h, fill, outline, behind := behind or NIGHT, radius, pic, pic_colour)
        if key not in self.images:
            im = Image.new("RGB", (w * 3, h * 3), behind)
            ImageDraw.Draw(im).rounded_rectangle([0, 0, w * 3 - 1, h * 3 - 1], self.px(radius) * 3, fill=fill,
                                                 outline=outline, width=self.px(1) * 3 if outline else 0)
            im = im.resize((w, h), Image.LANCZOS)
            if pic:
                p = icon(pic, self.px(20), rgb(pic_colour or TEXT), rgb(pic_colour or GOLD))
                im.paste(p, (self.px(14), (h - p.height) // 2), p)
            self.images[key] = ImageTk.PhotoImage(im)
        return self.images[key]

    def button(self, parent, text, cmd, w=None, h=40, pic=None, on=False, size=14, behind=None, fill=None, fg=None, left=False,
               radius=12, font=None):
        """A rounded button w by h; gold when it is on. Without w it is as wide as its words need."""
        behind, fill, fg = behind or NIGHT, fill or CARD, ON if on else fg or TEXT
        face = font or (self.bold if on else self.sans)
        if w is None:
            w = self.measure(text, size, font or self.bold) + (58 if pic else 30)
        W, H = self.px(w), self.px(h)
        colours = (GOLD, GOLD_HOVER) if on else (fill, HOVER)
        look = [self.shape(W, H, c, None, behind, radius, pic, ON if on else None) for c in colours]
        b = tk.Label(parent, image=look[0], text=text, compound="center", bg=behind, fg=fg, cursor="hand2", bd=0, padx=0, pady=0,
                     font=self.font(size, face))
        word = None
        if left or pic:  # the words next to the icon, not in the middle of the button
            b.configure(text="")
            word = tk.Label(b, text=text, bg=colours[0], fg=fg, font=b.cget("font"), cursor="hand2", bd=0, padx=0, pady=0)
            word.place(x=self.px(44 if pic else 14), rely=0.5, anchor="w")

        def paint(i):
            b.configure(image=look[i])
            if word:
                word.configure(bg=colours[i])
        for part in filter(None, (b, word)):
            part.bind("<Enter>", lambda e: self.busy or paint(1))
            part.bind("<Leave>", lambda e: paint(0))
            part.bind("<Button-1>", lambda e: self.busy or cmd())
        return b

    def flow(self, parent, items, width, h=36, size=13, gap=8, radius=18):
        """Buttons one after another, on as many lines as they need and all about as long. items: (words, command, on, quiet)."""
        box = tk.Frame(parent, bg=NIGHT)
        long = [self.measure(words, size, self.bold) for words, *_ in items]
        more = next((n for n in (30, 26, 22) if sum(long) + (n + gap) * len(long) - gap <= width), 30)
        whole = sum(long) + (more + gap) * len(long)
        lines = -(-(whole - gap) // width)
        if lines > 1:
            width = min(width, whole / lines + max(long) / 2 + more)
        line, left = None, 0
        for words, cmd, on, quiet in items:
            w = self.measure(words, size, self.bold) + more
            if line is None or w > left:
                first = line is None
                line, left = tk.Frame(box, bg=NIGHT), width
                line.pack(anchor="w", pady=(0 if first else self.px(gap), 0))
            self.button(line, words, cmd, w, h, on=on, size=size, fg=MUTED if quiet else None, radius=radius
                        ).pack(side="left", padx=(0, self.px(gap)))
            left -= w + gap
        return box

    def segments(self, parent, options: dict, now, done, w, behind=None, fonts=None):
        """A few choices side by side, one of them gold."""
        behind = behind or NIGHT
        f = tk.Frame(parent, bg=behind)
        each = (w - 6 * (len(options) - 1)) / len(options)
        for i, (key, name) in enumerate(options.items()):
            self.button(f, name, lambda k=key: k == now or done(k), each, 34, on=key == now, size=13, behind=behind,
                        fill=CARD if behind == NIGHT else NIGHT, radius=10, font=(fonts or {}).get(key)
                        ).grid(row=0, column=i, padx=(0 if i == 0 else self.px(6), 0))
        return f

    def switch(self, parent, on, cmd, behind=None):
        behind = behind or CARD
        w, h = self.px(40), self.px(22)
        key = ("switch", on, behind)
        if key not in self.images:
            im = Image.new("RGB", (w * 3, h * 3), behind)
            d = ImageDraw.Draw(im)
            d.rounded_rectangle([0, 0, w * 3 - 1, h * 3 - 1], h * 1.5, fill=GOLD if on else LINE)
            r, x = h * 1.1, (w * 3 - h * 1.5) if on else h * 1.5
            d.ellipse([x - r, h * 1.5 - r, x + r, h * 1.5 + r], fill=ON if on else MUTED)
            self.images[key] = ImageTk.PhotoImage(im.resize((w, h), Image.LANCZOS))
        b = tk.Label(parent, image=self.images[key], bg=behind, cursor="hand2", bd=0)
        b.bind("<Button-1>", lambda e: self.busy or cmd())
        return b

    def card(self, parent, w, h):
        """A box to put rows in."""
        f = tk.Frame(parent, bg=NIGHT, width=self.px(w), height=self.px(h))
        f.pack_propagate(False)
        tk.Label(f, image=self.shape(self.px(w), self.px(h), CARD, radius=16), bg=NIGHT, bd=0).place(x=0, y=0)
        return f

    def entry(self, parent, w, h=40, text="", hint="", size=14):
        """A field to type in, as (box, field)."""
        box = tk.Label(parent, image=self.shape(self.px(w), self.px(h), CARD, LINE), bg=NIGHT, bd=0)
        field = tk.Entry(box, bg=CARD, fg=TEXT, insertbackground=GOLD, relief="flat", bd=0, highlightthickness=0, font=self.font(size),
                         selectbackground=GOLD, selectforeground=ON)
        field.insert(0, text)
        field.place(x=self.px(16), rely=0.5, anchor="w", width=self.px(w - 32))
        if hint:
            ghost = tk.Label(box, text=hint, bg=CARD, fg=MUTED, font=self.font(size), bd=0, padx=0, pady=0, cursor="xterm")
            ghost.bind("<Button-1>", lambda e: field.focus_set())

            def show(*_):
                ghost.place(x=self.px(18), rely=0.5, anchor="w") if not field.get() else ghost.place_forget()
            field.bind("<KeyRelease>", show, add="+")
            show()
        return box, field

    @staticmethod
    def cut(path: Path, w, h):
        with Image.open(path) as im:
            im.draft("RGB", (w * 2, h * 2))  # a big photo is read at a smaller size, which is much faster
            return ImageOps.fit(im.convert("RGB"), (w, h), Image.BILINEAR if im.width > w * 4 else Image.LANCZOS)

    def shade(self, im, across, strength=190, tall=1.0):
        """Darken a photo softly towards the bottom, and with across "left" or "right" only on that side."""
        soft = Image.new("L", (48, 48))
        for y in range(48):
            for x in range(48):
                side = {"left": 1 - x / 47, "right": x / 47}.get(across, 1)
                down = max(0.0, (y / 47 - (1 - tall)) / tall)
                soft.putpixel((x, y), round(strength * down ** 1.5 * min(1, side * 1.35) ** 1.3))
        im.paste(rgb(INK), (0, 0), soft.resize(im.size, Image.BICUBIC))
        return im

    # ── pages ──
    def go(self, name, *args):
        self.page, self.args = name, args
        self.turn += 1
        self.keys = {}
        self.cfg = engine.load_config()
        self.state = engine.load_state(self.cfg)
        for w in self.nav.winfo_children():
            w.destroy()
        for key, word, pic in (("today", "Today", "today"), ("wallpapers", "Wallpapers", "photos"),
                               *([("widget", "Widgets", "widget")] if desktop.HAS_WIDGET else []), ("settings", "Settings", "settings")):
            here = key == PARENTS.get(name, name)
            self.button(self.nav, word, lambda k=key: self.go(k), SIDE_W - 28, 42, pic=pic, behind=SIDE,
                        fill=CARD if here else SIDE, fg=TEXT if here else MUTED).pack(pady=self.px(3))
        old = self.body
        self.body = tk.Frame(self.main, bg=NIGHT, width=self.px(self.wide), height=self.px(self.tall))
        self.body.pack_propagate(False)
        getattr(self, f"_{name}")(self.body, *args)
        self.body.place(x=self.px(PAD), y=self.px(TOP))  # drawn before the old one goes, so nothing flashes
        self.root.update_idletasks()
        if old:
            old.destroy()

    def again(self):
        self.go(self.page, *self.args)

    def title(self, page, text, about, gap=18):
        self.label(page, text, 34, font=self.serif).pack(anchor="w")
        self.label(page, about, 13, MUTED).pack(anchor="w", pady=(self.px(2), self.px(gap)))

    # today
    def _today(self, page):
        import wallpaper_core as core
        st = self.state
        moods = tk.Frame(page, bg=NIGHT)
        moods.pack(side="bottom", fill="x")
        head = tk.Frame(moods, bg=NIGHT)
        head.pack(fill="x", pady=(0, self.px(10)))
        self.label(head, "How is your heart today?", 27, font=self.serif).pack(side="left")
        hy, hm, hd = core.to_hijri(dt.date.today(), int(self.cfg["hijri_offset"]))
        self.label(head, f"{dt.date.today():%A}  ·  {hd} {core.HIJRI_MONTHS[hm - 1]} {hy}", 13, MUTED).pack(side="right", anchor="s", pady=(0, self.px(5)))
        self.flow(moods, [(name, lambda m=m: self.pick(None if st["mood"] == m else m), st["mood"] == m, False) for m, name in LABELS.items()],
                  self.wide).pack(anchor="w")
        more = tk.Frame(moods, bg=NIGHT)
        more.pack(fill="x", pady=(self.px(14), 0))
        self.label(more, "Colour", 13, MUTED).pack(side="left", padx=(0, self.px(8)))
        for c in DOTS:
            dot = tk.Label(more, image=self.dot(c, st.get("colour") == c), bg=NIGHT, bd=0, cursor="hand2")
            dot.bind("<Button-1>", lambda e, c=c: self.busy or self.board(colour=None if st.get("colour") == c else c))
            dot.bind("<Enter>", lambda e, c=c: self.busy or self.say(c.capitalize(), stay=True, quiet=True))
            dot.bind("<Leave>", lambda e: self.busy or self.say(""))
            dot.pack(side="left")
        self.label(more, "Feel", 13, MUTED).pack(side="left", padx=(self.px(18), self.px(8)))
        for f, name in FEELS.items():
            on = st.get("feel") == f
            self.button(more, name, lambda f=f, on=on: self.board(feel=None if on else f), self.measure(name, 12, self.bold) + 22, 28, on=on, size=12,
                        radius=14).pack(side="left", padx=(0, self.px(5)))
        if st["mood"]:
            also = st.get("mood2")
            b = self.button(more, f"and {LABELS[also].lower()}" if also else "and a little…", lambda: self.second_menu(b), None, 28, size=12, radius=14,
                            fg=GOLD if also else MUTED)
            b.pack(side="right")
        moods.update_idletasks()
        self._hero(page, self.px(self.wide), self.px(self.tall) - moods.winfo_reqheight() - self.px(20))

    def dot(self, colour, on):
        key = ("dot", colour, on)
        if key not in self.images:
            n = self.px(28)
            im = Image.new("RGB", (n * 4, n * 4), NIGHT)
            d = ImageDraw.Draw(im)
            c, r = n * 2, self.px(9) * 4
            if on:
                ring = self.px(13) * 4
                d.ellipse([c - ring, c - ring, c + ring, c + ring], fill=TEXT)
                ring -= self.px(2) * 4
                d.ellipse([c - ring, c - ring, c + ring, c + ring], fill=NIGHT)
            d.ellipse([c - r, c - r, c + r, c + r], fill=DOTS[colour])
            self.images[key] = ImageTk.PhotoImage(im.resize((n, n), Image.LANCZOS))
        return self.images[key]

    def board(self, **new):
        self.change("Finding a wallpaper like that…" if any(new.values()) else "Setting a wallpaper…", **new)

    def menu(self):
        return tk.Menu(self.root, tearoff=0, bg=CARD, fg=TEXT, activebackground=GOLD, activeforeground=ON, bd=0, relief="flat",
                       selectcolor=GOLD, font=self.font(13))

    def second_menu(self, at):
        menu = self.menu()
        self.second = tk.StringVar(value=self.state.get("mood2") or "")
        for key, name in (("", "Nothing else"), *((k, v) for k, v in LABELS.items() if k != self.state["mood"])):
            menu.add_radiobutton(label=name, variable=self.second, value=key, command=lambda k=key: self.board(mood2=k or None))
        menu.tk_popup(at.winfo_rootx(), at.winfo_rooty() + at.winfo_height())

    def _hero(self, page, W, H):
        """Today's wallpaper, drawn for this shape, with its name and what can be done with it."""
        import wallpaper_core as core
        self.showing = self._stamp()
        photo = engine.find_photo(self.cfg, self.state.get("bg"))
        at = (self.state.get("text_box") or [.6, 0, .8, 1])[0]
        side = "right" if at < .2 else "left"  # across from the text
        view = tk.Canvas(page, width=W, height=H, bg=NIGHT, highlightthickness=0, bd=0)
        view.pack(side="top")
        view.create_image(0, 0, anchor="nw", tags="back")
        what = (self.showing, str(photo), W, H)

        def show(im, box=None):
            self.hero = (what, ImageTk.PhotoImage(self._round(im, 20, NIGHT)), im.resize((128, 72), Image.BOX), box or self.hero[3])
            view.itemconfigure("back", image=self.hero[1])
            fit_name()

        def fit_name():
            """As large as there is room for beside the text of the wallpaper, and light or dark, whichever stands out."""
            small, box = self.hero[2], self.hero[3] or self.state.get("text_box")
            if not photo or not small:
                return
            left, right = x0, W / self.k - m
            if box and box[3] * H > (y - 84) * self.k:  # they would meet
                if side == "left":
                    right = box[0] * W / self.k - 18
                else:
                    left = max(x0, box[2] * W / self.k + 18)
            room, words = right - left, title
            size = next((n for n in (36, 32, 28, 24, 21) if self.measure(title, n, self.serif) <= room), 18)
            while self.measure(words, size, self.serif) > room and len(words) > 8:
                words = words.rstrip("…")[:-1].rstrip() + "…"
            view.itemconfigure("title", text=words, font=self.font(size, self.serif))
            view.coords("title", self.px(left), self.px(y - 40))
            view.coords("about", self.px(left + 1), self.px(y - 18))
            light, dark = (core.luminance(tuple(v // 257 for v in self.root.winfo_rgb(c))) for c in (CREAM, INK))
            for tag in ("title", "about"):
                l, t, r, b = (v * n / s for v, n, s in zip(view.bbox(tag), (128, 72) * 2, (W, H) * 2))
                data = small.crop((int(l), int(t), int(r) + 1, int(b) + 1)).convert("RGB").tobytes()
                levels = sorted(core.luminance(data[i:i + 3]) for i in range(0, len(data), 3))
                cream, ink = core.contrast(light, levels[len(levels) * 19 // 20]), core.contrast(dark, levels[len(levels) // 20])
                view.itemconfigure(tag, fill=CREAM if cream >= ink else INK)

        buttons = [("shuffle", "Shuffle", self.shuffle), ("photos", "Another photo", self.new_photo), ("copy", "Copy the text", self.copy_text),
                   ("save", "Save the picture", self.save_image), ("read", "Read more about it", self.read_more)]
        r, gap, m = 42, 8, 26
        first = self.measure("Shuffle", 14, self.bold) + 60
        x = x0 = m if side != "right" else W / self.k - m - first - (r + gap) * (len(buttons) - (0 if photo else 1))
        y = H / self.k - m - r
        if photo:
            a = engine.about(photo)
            title = a.get("name", "Your own photo")
            view.create_text(0, 0, text=title, fill=CREAM, anchor="sw", tags="title")
            view.create_text(0, 0, text=f"{a['kind']}  ·  {a['by']}" if a and a["by"] != "Unknown" else a.get("kind", "From your photos"),
                             font=self.font(13), fill=CREAM, anchor="sw", tags="about")
        if self.hero[0] == what:
            view.itemconfigure("back", image=self.hero[1])
            fit_name()
        else:
            self.hero = (None, *self.hero[1:3], None)
            try:
                show(self.cut(photo or engine.current_image(), W, H))
            except (OSError, AttributeError, TypeError):  # none yet, or being written this moment
                view.itemconfigure("back", image=self.shape(W, H, CARD, radius=20))
            self.hero = (None, *self.hero[1:])
            if self.showing:
                turn, st, cfg = self.turn, dict(self.state), self.cfg

                def done(result, error):
                    if turn == self.turn and result:
                        show(result[0], result[1].box)
                self.work(lambda: engine.draw(cfg, st, dt.date.today(), (W, H), photo, engine.light_now(cfg)), done)

        for i, (pic, words, cmd) in enumerate(buttons):
            w = first if i == 0 else r
            self.spot(view, x, y, w, r, pic, words, cmd, gold=i == 0)
            x += w + gap
        if photo:
            self.spot(view, x, y, r, r, "heart", "Favourite", lambda: self.like(photo), liked=lambda: photo in engine.favourites(self.cfg))

    def glass(self, w, h, pic, gold=False, bright=False, filled=False):
        """A round-ended see-through button for on a photo, with its icon."""
        key = ("glass", w, h, pic, gold, bright, filled)
        if key not in self.images:
            W, H = self.px(w), self.px(h)
            mask = Image.new("L", (W * 4, H * 4))
            ImageDraw.Draw(mask).rounded_rectangle([0, 0, W * 4 - 1, H * 4 - 1], H * 2, fill=255)
            colour = (GOLD_HOVER if bright else GOLD) if gold else INK
            strength = 255 if gold else 205 if bright else 140
            im = Image.new("RGBA", (W, H), (*rgb(colour), 0))
            im.putalpha(mask.resize((W, H), Image.BOX).point(lambda v: v * strength // 255))
            ink = ON if gold else CREAM
            p = icon(pic, self.px(20), rgb(GOLD if filled else ink), rgb(ink if gold else "#e6c98a"), fill=filled)
            im.alpha_composite(p, (self.px(16) if w > h else (W - p.width) // 2, (H - p.height) // 2))
            self.images[key] = ImageTk.PhotoImage(im)
        return self.images[key]

    def spot(self, view, x, y, w, h, pic, words, cmd, gold=False, liked=None):
        """Such a button on a canvas. Only a wide one shows its words; the others say them below the page."""
        tag = f"spot-{words}"

        def paint(bright=False):
            view.itemconfigure(tag + "i", image=self.glass(w, h, pic, gold, bright, bool(liked and liked())))
        view.create_image(self.px(x), self.px(y), anchor="nw", tags=(tag, tag + "i"))
        paint()
        if w > h:
            view.create_text(self.px(x + 44), self.px(y + h / 2), text=words, anchor="w", font=self.font(14, self.bold), fill=ON if gold else CREAM, tags=tag)
        view.tag_bind(tag, "<Enter>", lambda e: (paint(True), view.configure(cursor="hand2"), w > h or self.busy or self.say(words, stay=True, quiet=True)))
        view.tag_bind(tag, "<Leave>", lambda e: (paint(), view.configure(cursor=""), w > h or self.busy or self.say("")))
        view.tag_bind(tag, "<Button-1>", lambda e: self.busy or (cmd(), view.winfo_exists() and paint(True)))

    # wallpapers
    def _wallpapers(self, page):
        head = tk.Frame(page, bg=NIGHT)
        head.pack(fill="x", pady=(0, self.px(12)))
        self.label(head, "Wallpapers", 34, font=self.serif).pack(side="left")
        box, field = self.entry(head, 290, 40, self.query, "Search: sea, blue, Madinah…")
        box.pack(side="right", anchor="s")
        row = tk.Frame(page, bg=NIGHT)
        row.pack(fill="x", pady=(0, self.px(8)))
        for key, name in (("both", "All"), ("favourites", "Favourites"), ("mine", "My photos")):
            self.button(row, name, lambda k=key: self.look_at(k), None, 34, on=self.view == key and not self.query, size=13, radius=17
                        ).pack(side="left", padx=(0, self.px(8)))
        if name := library.title(self.view):
            self.button(row, name + "  ×", lambda: self.look_at("both"), None, 34, on=True, size=13, radius=17).pack(side="left")
        self.button(row, "Add photos", self.add_photos, 138, 34, pic="add", size=13, radius=17).pack(side="right")
        which = self.which()
        if self.cfg["photos"] == which:
            self.label(row, "Your daily wallpaper comes from these", 13, GOLD).pack(side="right", padx=(0, self.px(14)))
        elif which and not self.query and engine.photos_in(self.cfg, which):
            self.button(row, "Use these every day", lambda: self.choose_source(which), None, 34, size=13, radius=17, fg=GOLD
                        ).pack(side="right", padx=(0, self.px(8)))
        row = tk.Frame(page, bg=NIGHT)
        row.pack(fill="x", pady=(0, self.px(12)))
        for c in library.COLOURS:
            on = self.filters.get("colour") == c
            b = tk.Label(row, image=self.dot(c, on), bg=NIGHT, bd=0, cursor="hand2")
            b.bind("<Button-1>", lambda e, c=c, on=on: self.narrow(colour=None if on else c))
            b.pack(side="left", padx=(0, self.px(4)))
        for group, word, names in (("time", "Any time of day", library.TIMES), ("feel", "Any feel", library.GROUPS["feel"]), ("order", "", library.ORDERS)):
            now = self.order if group == "order" else self.filters.get(group)
            options = {k: v if group == "order" else v[0] for k, v in names.items()}
            b = self.button(row, (options[now] if now else word) + "  ▾", lambda: None, None, 30, size=12, radius=15,
                            fg=GOLD if now and now != "new" else MUTED)
            b.bind("<Button-1>", lambda e, b=b, g=group, w=word, o=options, n=now: self.choices(b, g, {**({None: w} if w else {}), **o}, n))
            b.pack(side="right" if group == "order" else "left", padx=(self.px(8), 0))
        if self.filters:
            self.button(row, "Clear", lambda: self.narrow(colour=None, time=None, feel=None), None, 30, size=12, radius=15).pack(side="left", padx=(self.px(8), 0))
        rest = tk.Frame(page, bg=NIGHT)
        rest.pack(fill="both", expand=True)
        rest.pack_propagate(False)
        page.update_idletasks()
        self._grid(rest)

        def search():
            if field.winfo_exists() and field.get().strip() != self.query:
                self.query, self.place = field.get().strip(), 0
                if self.view != "both" and self.query:
                    self.view = "both"
                    self.again()  # the search goes through all of them
                    return
                self.turn += 1
                for w in rest.winfo_children():
                    w.destroy()
                self._grid(rest, take_keys=False)
        field.bind("<KeyRelease>", lambda e: self.root.after(220, search), add="+")
        self.field = field
        if self.query:
            field.focus_set()
            field.icursor("end")
        self.keys["Return"] = lambda: None

    def choices(self, at, group, options, now):
        """A small menu under a button."""
        menu, self.chosen = self.menu(), tk.StringVar(value=now or "")
        for key, name in options.items():
            menu.add_radiobutton(label=name, variable=self.chosen, value=key or "", command=lambda k=key: self.narrow(**{group: k}))
        menu.tk_popup(at.winfo_rootx(), at.winfo_rooty() + at.winfo_height())

    def narrow(self, order=None, **new):
        self.order = order or self.order
        self.filters = {k: v for k, v in {**self.filters, **new}.items() if v}
        self.place = 0
        self.again()

    def which(self) -> str | None:
        """What is listed, as config.json has it. None for what can't be a daily source."""
        narrowed = [f"{k}:{v}" for k, v in sorted(self.filters.items())]
        if self.view in ("favourites", "mine"):
            return None if narrowed else self.view
        return "+".join(([self.view] if ":" in self.view else []) + narrowed) or "both"

    def listed(self) -> list[Path]:
        entry = lambda p: engine.catalog().get(p.stem)  # noqa: E731
        photos = engine.search(self.cfg, self.query) if self.query else engine.photos_in(self.cfg, self.which() or self.view)
        if self.filters and (self.query or not self.which()):
            photos = [p for p in photos if entry(p) and library.belongs(entry(p), "+".join(f"{k}:{v}" for k, v in self.filters.items()))]
        if self.order == "new" and (self.query or self.view in ("favourites", "mine") or self.view.startswith("like:")):
            return photos  # these have an order of their own
        return library.ordered(photos, self.order, entry)

    def _shelves(self, photos):
        """The rows of the first page: (heading, how many side by side, shape, tiles). A tile is (cover, name, about, group, badge)."""
        pick, used = random.Random(dt.date.today().isoformat()), set()  # other covers every day
        hour, day = library.hour_now(dt.datetime.now(), self.cfg["widget"]["city"]), library.day_now(dt.date.today(), int(self.cfg["hijri_offset"]))
        entry = engine.catalog()

        def tiles(groups, now=None):
            out = []
            for which in sorted(groups, key=lambda g: g != now):
                some = [p for p in photos if p.stem in entry and library.belongs(entry[p.stem], which)]
                if some:
                    good = [p for p in some if "cover" in entry[p.stem]["look"]] or some
                    cover = pick.choice([p for p in good if p not in used] or good)
                    used.add(cover)
                    group, _, name = which.partition(":")
                    name, about, _ = library.GROUPS[group][name]
                    out.append((cover, name, about, which, now == which and ("Today" if group == "day" else "For now")))
            return out
        return (("For this moment", 4, "wide", tiles([f"hour:{k}" for k in library.HOURS], f"hour:{hour}")),
                ("Categories", 8 if self.wide < 1500 else 16, "sign", tiles(library.CATEGORIES)),
                ("Collections", 4 if self.wide < 1500 else 6, "wide", tiles([f"set:{k}" for k in library.SETS if f"set:{k}" not in library.CATEGORIES])),
                ("Days of the year", len(library.DAYS), "small", tiles([f"day:{k}" for k in library.DAYS], f"day:{day}")))

    def _grid(self, page, take_keys=True):
        """Collections and categories to go into, then the wallpapers. Pictures are read as they come into sight."""
        self.list = photos = self.listed()
        if not photos:
            self.label(page, "Nothing like that here. Try a place, a colour or a feeling." if self.query else
                       "Click the heart on a wallpaper to keep it here." if self.view == "favourites" else
                       "You haven't added any photos yet." if self.view == "mine" else "No wallpapers here yet.",
                       14, MUTED).pack(pady=(self.px(150), 0))
            return
        view = tk.Canvas(page, bg=NIGHT, highlightthickness=0, bd=0)
        view.pack(fill="both", expand=True)
        W, gap = self.px(self.wide), self.px(12)
        cells, y = [], 0  # (x, y, w, h, photo, name, the view it opens, about, shape, badge)

        def words(text, y):
            view.create_text(0, y, text=text, anchor="nw", fill=TEXT, font=self.font(15, self.bold))
            return y + self.px(32)

        def row(tiles, across, high, y, shape="wide", foot=0):
            for i, (photo, name, about, opens, badge) in enumerate(tiles):
                n = i % across
                x0, x1 = round((W + gap) * n / across), round((W + gap) * (n + 1) / across) - gap
                cells.append((x0, y + i // across * (high + foot + gap), x1 - x0, high, photo, name, opens, about, shape, badge))
            return y + (len(tiles) + across - 1) // across * (high + foot + gap)
        if self.view == "both" and not self.query and not self.filters:
            for text, across, shape, tiles in self._shelves(photos):
                w = (W + gap) / across - gap
                high, foot = {"wide": (w * .52, 44), "sign": (w, 26), "small": (w * .62, 26)}[shape]
                y = row(tiles, across, round(high), words(text, y), shape, self.px(foot)) + self.px(16)
        if self.view != "both" or self.query or self.filters:
            y = words(f"{len(photos)} wallpaper{'s' * (len(photos) != 1)}", y)
        else:
            y = words(f"All {len(photos)}", y)
        across = max(3, int(self.wide // 232))
        own_from = len(cells)
        y = row([(p, None, None, None, None) for p in photos], across, round((W + gap) / across * .6), y)
        liked, own = set(engine.favourites(self.cfg)), set(engine.my_photos(self.cfg))
        view.configure(scrollregion=(0, 0, W, y), yscrollincrement=self.px(40))
        seen, turn, waiting, reading = set(), self.turn, [], {}
        R = self.px(32)

        def blank(w, h, shape):
            return self.shape(w, h, CARD, radius=24 if shape == "sign" else 16)

        def heart(i):
            x, y, w, _, photo, *_ = cells[i]
            view.delete(f"heart{i}")
            if i >= own_from and photo in liked:
                view.create_image(x + w - R - self.px(2), y + self.px(2), image=self.heart(R, True), anchor="nw", tags=f"heart{i}")

        def key_of(i):
            _, _, w, h, photo, _, _, _, shape, _ = cells[i]
            return (str(photo), w, h, shape)

        def show(i, im=None):
            x, y, w, h, photo, name, _, about, shape, badge = cells[i]
            if im:
                self.photos[key_of(i)] = ImageTk.PhotoImage(im)
            view.itemconfigure(f"photo{i}", image=self.photos.get(key_of(i)) or blank(w, h, shape))
            if badge:
                view.create_image(x + self.px(10), y + self.px(10), anchor="nw", image=self.badge(badge))
            if name:
                pass
            elif photo in own and (m := engine.mood_of(photo)):
                view.create_text(x + self.px(12), y + h - self.px(10), text=LABELS[m], anchor="sw", fill=CREAM, font=self.font(12, self.bold))
            heart(i)

        def read(i):  # on another thread, so nothing of the window may be touched here
            _, _, w, h, photo, _, _, _, shape, _ = cells[i]
            try:
                im = self.cut(photo, w, h)
                if photo in own and engine.mood_of(photo):
                    self.shade(im, None, 200, .4)
                reading[i] = self._sign(im, NIGHT) if shape == "sign" else self._round(im, 16, NIGHT)
            except Exception:  # not a picture after all, or gone
                reading[i] = False

        def fill():  # only what is in sight and a little more, four at a time
            if turn != self.turn or not view.winfo_exists():
                return
            for i in [i for i, im in reading.items() if im is not None]:
                show(i, reading.pop(i) or None)
            top, high = view.canvasy(0), max(view.winfo_height(), self.px(self.tall))  # not on screen yet the first time
            todo = [i for i, c in enumerate(cells) if i not in seen and c[1] + c[3] > top - high * .4 and c[1] < top + high * 1.5]
            todo.sort(key=lambda i: cells[i][1] + cells[i][3] <= top)  # what is above comes last
            for i in [i for i in todo if key_of(i) in self.photos]:
                seen.add(i)
                todo.remove(i)
                show(i)
            for i in todo[:4 - len(reading)]:
                seen.add(i)
                reading[i] = None
                threading.Thread(target=read, args=(i,), daemon=True).start()
            waiting[:] = [view.after(8, fill)] if reading else []

        def scrolled():
            self.place = view.yview()[0]
            if not waiting:
                fill()

        def wheel(e):
            if y > view.winfo_height():
                view.yview_scroll(-2 if getattr(e, "delta", 0) > 0 or e.num == 4 else 2, "units")
                scrolled()
                move(e)
        for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            view.bind(ev, wheel)
        for key, by in (("<Prior>", -1), ("<Next>", 1)):
            view.bind(key, lambda e, by=by: (view.yview_scroll(by, "pages"), scrolled()))
        if take_keys:
            view.focus_set()

        def at(e):
            """The cell under the mouse, and whether the mouse is on its heart."""
            x, y = e.x, view.canvasy(e.y)
            for i, (cx, cy, w, h, *_) in enumerate(cells):
                if cx <= x < cx + w and cy <= y < cy + h + (self.px(26) if i < own_from else 0):
                    return i, i >= own_from and x > cx + w - R - self.px(4) and y < cy + R + self.px(4)
            return None, False

        def move(e):
            i, _ = at(e)
            view.configure(cursor="" if i is None else "hand2")
            view.delete("over")
            if i is not None and i >= own_from and cells[i][4] not in liked:
                x, y, w, *_ = cells[i]
                view.create_image(x + w - R - self.px(2), y + self.px(2), image=self.heart(R, False), anchor="nw", tags="over")

        def click(e):
            i, on_heart = at(e)
            if i is None or self.busy:
                return
            photo, opens = cells[i][4], cells[i][6]
            if opens:
                self.look_at(opens)
            elif on_heart:
                self.like(photo)
                liked.symmetric_difference_update([photo])
                heart(i)
                move(e)
            else:
                self.go("preview", i - own_from)

        def right_click(e):
            i, _ = at(e)
            if i is not None and i >= own_from and not self.busy:
                self.photo_menu(e, cells[i][4], cells[i][4] in own)
        view.bind("<Motion>", move)
        view.bind("<Leave>", lambda e: view.delete("over"))
        view.bind("<Button-1>", click)
        view.bind("<Button-2>" if sys.platform == "darwin" else "<Button-3>", right_click)
        for i, (x, cy, w, h, _, name, _, about, shape, _) in enumerate(cells):
            view.create_image(x, cy, image=blank(w, h, shape), anchor="nw", tags=f"photo{i}")
            if name and shape == "wide":
                view.create_text(x + self.px(2), cy + h + self.px(7), text=name, anchor="nw", fill=TEXT, font=self.font(13, self.bold))
                view.create_text(x + self.px(2), cy + h + self.px(25), text=about, anchor="nw", fill=MUTED, font=self.font(11))
            elif name:
                size = next((n for n in (12, 11, 10) if self.measure(name, n) * self.k <= w), 9)
                view.create_text(x + w / 2, cy + h + self.px(6), text=name, anchor="n", fill=TEXT, font=self.font(size))
        view.yview_moveto(self.place)
        page.update_idletasks()
        fill()

    def look_at(self, which):
        self.view, self.query, self.place, self.filters = which, "", 0, {}
        self.go("wallpapers")

    def _sign(self, im, behind):
        """A picture in the shape of Noor's sign: clear inside the letter and its diamond, faint around them."""
        w, h = im.size
        if ("sign", w, h) not in self.images:
            n = 3 * min(w, h)
            shapes = Image.new("L", (n, n))
            d = ImageDraw.Draw(shapes)
            for path in SIGN:
                d.polygon([(x * n / 120, y * n / 120) for x, y in path], fill=255)
            shapes = shapes.crop(shapes.getbbox())
            wide = round(w * 3 * .86)
            shapes = shapes.resize((wide, round(shapes.height * wide / shapes.width)), Image.LANCZOS)
            mask = Image.new("L", (w * 3, h * 3))
            mask.paste(shapes, ((w * 3 - wide) // 2, (h * 3 - shapes.height) // 2))
            self.images["sign", w, h] = mask.resize((w, h), Image.LANCZOS)
        faint = Image.blend(im, Image.new("RGB", im.size, CARD), .68)
        light = sorted(im.convert("L").resize((16, 16), Image.BOX).tobytes())[160]
        im = ImageEnhance.Color(ImageEnhance.Brightness(im).enhance(max(1, min(3.2, 185 / max(light, 1))))).enhance(1.12)
        faint.paste(im, (0, 0), self.images["sign", w, h])
        return self._round(faint, 24, behind)

    def badge(self, text):
        key = ("badge", text, GOLD)
        if key not in self.images:
            w, h = self.px(self.measure(text, 11, self.bold) + 18), self.px(22)
            im = Image.new("RGBA", (w * 4, h * 4))
            ImageDraw.Draw(im).rounded_rectangle([0, 0, w * 4 - 1, h * 4 - 1], h * 2, fill=GOLD)
            im = im.resize((w, h), Image.LANCZOS)
            f = ImageFont.truetype(str(ROOT / "fonts" / "Inter-SemiBold.ttf"), self.px(11))
            ImageDraw.Draw(im).text((w / 2, h / 2), text, font=f, fill=ON, anchor="mm")
            self.images[key] = ImageTk.PhotoImage(im)
        return self.images[key]

    def heart(self, size, on):
        """A heart to put on a photo, on a dark round spot."""
        key = ("heart", size, on)
        if key not in self.images:
            im = Image.new("RGBA", (size * 4, size * 4))
            ImageDraw.Draw(im).ellipse([size * .5, size * .5, size * 3.5, size * 3.5], fill=(10, 18, 32, 170))
            im = im.resize((size, size), Image.BOX)
            p = icon("heart", round(size * .48), (230, 201, 138) if on else (248, 243, 232), fill=on)
            im.alpha_composite(p, ((size - p.width) // 2, (size - p.height) // 2))
            self.images[key] = ImageTk.PhotoImage(im)
        return self.images[key]

    def like(self, p):
        on = p not in engine.favourites(self.cfg)
        self.cfg = engine.set_favourite(self.cfg, p, on)
        self.say("Added to your favourites" if on else "Taken out of your favourites")

    def _preview(self, page, i):
        """One wallpaper, large, with today's text on it as it would be on the desktop."""
        if not self.list:
            return self._wallpapers(page)
        i = min(i, len(self.list) - 1)
        photo = self.list[i]
        own, about = photo in engine.my_photos(self.cfg), engine.about(photo)
        head = tk.Frame(page, bg=NIGHT)
        head.pack(fill="x", pady=(0, self.px(14)))
        self.button(head, "Back", lambda: self.go("wallpapers"), 84, 34, size=13, radius=17).pack(side="left")

        def step(n):
            self.go("preview", (i + n) % len(self.list))
        for text, n in (("›", 1), ("‹", -1)):
            self.button(head, text, lambda n=n: step(n), 40, 34, size=18, radius=17).pack(side="right", padx=(self.px(6), 0))
        self.label(head, f"{i + 1} of {len(self.list)}", 13, MUTED).pack(side="right", padx=(0, self.px(8)))
        self.keys.update({"Escape": lambda: self.go("wallpapers"), "Left": lambda: step(-1), "Right": lambda: step(1),
                          "Return": lambda: self.busy or self.use_photo(photo)})
        sw, sh = desktop.screen_size()
        W = min(self.px(self.wide), round((self.px(self.tall) - self.px(48 + 80)) * sw / sh))
        H = round(W * sh / sw)
        pic = tk.Label(page, bg=NIGHT, bd=0, cursor="hand2")
        pic.pack(expand=True)
        pic.bind("<Button-1>", lambda e: self.full_screen(i))
        self.show_wallpaper(pic, photo, W, H, 18)
        foot = tk.Frame(page, bg=NIGHT)
        foot.pack(side="bottom", fill="x", before=pic)
        words = tk.Frame(foot, bg=NIGHT)
        words.pack(side="left")
        self.label(words, about.get("name", "Your own photo"), 27, font=self.serif).pack(anchor="w")
        by = about and about["by"] not in ("Unknown", "Noor") and f"  ·  by {about['by']}" or ""
        mood = engine.mood_of(photo)
        line = self.label(words, about["kind"] + by if about else f"Comes up for {LABELS[mood].lower()}" if mood else "Can come up on any day", 13, MUTED)
        line.pack(anchor="w")
        if about.get("page"):
            line.configure(cursor="hand2")
            line.bind("<Button-1>", lambda e: webbrowser.open(about["page"]))
        self.button(foot, "Use it now", lambda: self.use_photo(photo), 130, 42, on=True, radius=21).pack(side="right")
        self.button(foot, "Full screen", lambda: self.full_screen(i), 116, 42, radius=21).pack(side="right", padx=self.px(8))
        liked = photo in engine.favourites(self.cfg)
        self.button(foot, "Favourite", lambda: (self.like(photo), self.again()), 132, 42, pic="heart", radius=21, fg=GOLD if liked else None).pack(side="right")
        if about:
            self.button(foot, "More like it", lambda: self.look_at(f"like:{photo.stem}"), 118, 42, radius=21).pack(side="right", padx=(0, self.px(8)))
        if own:
            b = self.button(foot, "Remove", lambda: self.remove_photo(photo), 92, 42, radius=21, fg=MUTED)
            b.pack(side="right", padx=(0, self.px(8)))
            c = self.button(foot, "Show it for…", lambda: self.mood_menu(photo).tk_popup(c.winfo_rootx(), c.winfo_rooty()), 120, 42, radius=21, fg=MUTED)
            c.pack(side="right", padx=(0, self.px(8)))

    def show_wallpaper(self, label, photo, W, H, radius):
        """The photo at once, then the same with the text on it."""
        turn, st, cfg = self.turn, dict(self.state), self.cfg

        def show(im):
            label.picture = ImageTk.PhotoImage(self._round(im, radius, NIGHT) if radius else im)
            label.configure(image=label.picture)
        try:
            show(self.cut(photo, W, H))
        except OSError:
            label.configure(image=self.shape(W, H, CARD, radius=radius))
        label.photo = photo

        def draw():
            return engine.draw(cfg, st, dt.date.today(), (W, H), photo, engine.light_now(cfg)) if turn == self.turn and label.photo == photo else None

        def done(result, error):
            if result and turn == self.turn and label.winfo_exists() and label.photo == photo:
                show(result[0])
        self.work(draw, done)

    def full_screen(self, i):
        top = self.full = tk.Toplevel(self.root, bg="black", cursor="none")
        top.attributes("-fullscreen", True)
        pic = tk.Label(top, bg="black", bd=0)
        pic.pack(fill="both", expand=True)
        top.update()
        at = [i]

        def step(n):
            at[0] = (at[0] + n) % len(self.list)
            self.show_wallpaper(pic, self.list[at[0]], top.winfo_width(), top.winfo_height(), 0)

        def leave(use=False):
            self.full = None
            top.destroy()
            self.root.focus_force()
            self.go("preview", at[0])
            if use:
                self.use_photo(self.list[at[0]])
        for key, do in (("<Escape>", leave), ("<Button-1>", leave), ("<Left>", lambda: step(-1)), ("<Right>", lambda: step(1)), ("<Return>", lambda: leave(True))):
            top.bind(key, lambda e, do=do: do())
        top.focus_force()
        step(0)

    # widgets
    def _widget(self, page):
        import weather
        import widget
        look = self.cfg["widget"]
        head = tk.Frame(page, bg=NIGHT)
        head.pack(fill="x", pady=(0, self.px(14)))
        words = tk.Frame(head, bg=NIGHT)
        words.pack(side="left")
        self.label(words, "Widgets", 34, font=self.serif).pack(anchor="w")
        self.label(words, "Drag one to any of the nine places. They line up by themselves, on your desktop too.", 13, MUTED).pack(anchor="w", pady=(self.px(2), 0))
        on = tk.Frame(head, bg=NIGHT)
        on.pack(side="right", anchor="s")
        self.switch(on, look["on"], lambda: self.look(on=not look["on"]), NIGHT).pack(side="right")
        self.label(on, "Show on my desktop", 14, font=self.bold).pack(side="right", padx=(0, self.px(12)))

        below = tk.Frame(page, bg=NIGHT)
        below.pack(fill="x")
        here = widget.pieces(look)

        def need_city(**then):
            self.go("city", then) if not look["city"] else self.look(**then)
        col = (self.wide - 20) / 2

        def pick(row, column, name, key, options, fonts=None):
            f = tk.Frame(below, bg=NIGHT)
            f.grid(row=row, column=column, sticky="w", padx=(0, self.px(20) if column == 0 else 0), pady=(self.px(10), 0))
            self.label(f, name, 13, MUTED).pack(anchor="w", pady=(0, self.px(5)))
            self.segments(f, options, look[key], lambda v: self.look(**{key: v}), col, fonts=fonts).pack()
        pick(0, 0, "Letters", "font", {"elegant": "Elegant", "classic": "Classic", "modern": "Modern", "airy": "Airy"}, self.samples)
        pick(0, 1, "Colour", "colour", {"auto": "Auto", "cream": "Cream", "gold": "Gold", "white": "White", "night": "Dark"})
        pick(1, 0, "Size", "size", {"s": "Small", "m": "Medium", "l": "Large"})
        pick(1, 1, "Clock", "hours", {"auto": "As Windows", "12": "12 hours", "24": "24 hours"})

        middle = tk.Frame(page, bg=NIGHT)
        middle.pack(fill="x", before=below, pady=(0, self.px(8)))
        panel = 236
        page.update_idletasks()
        room = self.tall - (head.winfo_reqheight() + below.winfo_reqheight()) / self.k - 14 - 10
        sw, sh = desktop.screen_size()
        W = self.px(min(self.wide - panel - 20, room * sw / sh))
        H = round(W * sh / sw)
        stage = tk.Canvas(middle, width=W, height=H, bg=NIGHT, highlightthickness=0, bd=0)
        stage.pack(side="left", anchor="n")
        self._stage(stage, W, H)

        hadith = self.cfg["show"] == "both"
        rows = [("Hadith below the ayah", hadith, lambda: self.setting(show="ayah" if hadith else "both")),
                ("Clock", look["time"], lambda: self.look(time=not look["time"])),
                ("Date", look["date"], lambda: self.look(date=not look["date"])),
                ("Hijri date", look["hijri"], lambda: self.look(hijri=not look["hijri"])),
                ("Next prayer", "prayer" in here, lambda: need_city(prayer="prayer" not in here)),
                ("Sehri and iftar", "fasting" in here, lambda: need_city(fasting="off" if "fasting" in here else "always")),
                ("Days to Ramadan", look["ramadan"], lambda: self.look(ramadan=not look["ramadan"])),
                ("Weather", "weather" in here, lambda: need_city(weather="weather" not in here)),
                ("Dhikr counter", look["dhikr"], lambda: self.look(dhikr=not look["dhikr"])),
                ("A line of my own", look["note_on"], lambda: self.look(note_on=not look["note_on"]))]
        w = self.wide - W / self.k - 20
        each = min(34, (room - 46 - 12) / len(rows))
        side = tk.Frame(middle, bg=NIGHT)
        side.pack(side="right", anchor="n")
        box = self.card(side, w, each * len(rows) + 12)
        box.pack()
        for i, (name, is_on, cmd) in enumerate(rows):
            y = self.px(6 + each * (i + .5))
            self.label(box, name, 14, bg=CARD, fg=TEXT if is_on else MUTED).place(x=self.px(18), y=y, anchor="w")
            if name.startswith("A line") and look["note_on"]:
                pen = self.label(box, "Edit", 13, GOLD, bg=CARD, cursor="hand2")
                pen.bind("<Button-1>", lambda e: self.go("note"))
                pen.place(x=self.px(w - 72), y=y, anchor="e")
            self.switch(box, is_on, cmd if not name.startswith("A line") or look["note_on"] or look["note"].strip() else lambda: self.go("note")
                        ).place(x=self.px(w - 16), y=y, anchor="e")
        self.button(side, "City and prayer times", lambda: self.go("times"), w, 36, size=13).pack(pady=(self.px(10), 0))
        if widget.shows_weather(look) and weather.latest(look["city"]) is None and self.weather_asked != "failed":
            self.fetch_weather(look["city"])

    def _stage(self, stage, W, H):
        """A small copy of the desktop, on which the pieces can be dragged."""
        import weather
        import widget
        look = self.cfg["widget"]
        image = engine.current_image() or engine.find_photo(self.cfg, self.state.get("bg"))
        try:
            back = self.cut(image, W, H)
        except (OSError, AttributeError, TypeError):
            back = Image.new("RGB", (W, H), LINE)
        self.stage_back = ImageTk.PhotoImage(self._round(back, 18, NIGHT))
        stage.create_image(0, 0, image=self.stage_back, anchor="nw")
        (sw, sh), area = desktop.screen_size(), desktop.work_area()
        k = H / 1080
        with engine.DRAWING:
            scene = widget.Scene(look, dt.datetime.now(), int(self.cfg["hijri_offset"]), (W, H), tuple(v * n / s for v, n, s in zip(area, (W, H, W, H), (sw, sh, sw, sh))),
                                 k, weather.latest(look["city"]) if widget.shows_weather(look) else None, self.weather_asked != "failed", None,
                                 self.state.get("text_box"), back, zoom=min(1.35, max(1.0, .56 / k)))
        self.pieces = {p: ImageTk.PhotoImage(pic) for p, (pic, _) in scene.pictures.items()}
        for p, (_, at) in scene.pictures.items():
            stage.create_image(*at, image=self.pieces[p], anchor="nw", tags=(p, "piece"))
        if not scene.pictures:
            stage.create_text(W / 2, H * .9, text="Turn one on and it shows here", font=self.font(14), fill=CREAM)
        grab = {}
        left, right = widget.room(scene.text_box, scene.area)
        m = widget.MARGIN * k
        spots = {"l": left + m, "c": (left + right) / 2, "r": right - m}, {"t": scene.area[1] + m, "m": (scene.area[1] + scene.area[3]) / 2, "b": scene.area[3] - m}

        def press(e):
            for p, (pic, (x, y)) in reversed(list(scene.pictures.items())):
                l, t, r, b = scene.boxes[p]
                if x + l - 8 <= e.x <= x + r + 8 and y + t - 8 <= e.y <= y + b + 8:
                    grab.update(piece=p, dx=e.x - x, dy=e.y - y, moved=False)
                    return

        def guide(slot):
            stage.delete("guide")
            for c, x in spots[0].items():
                stage.create_line(x, 0, x, H, fill=CREAM, dash=(2, 5), tags="guide")
                for r, y in spots[1].items():
                    n = self.px(6 if r + c == slot else 3)
                    stage.create_polygon(x, y - n, x + n, y, x, y + n, x - n, y, fill="#e6c98a" if r + c == slot else CREAM, tags="guide")
            stage.tag_raise("piece")

        def drag(e):
            if not grab:
                return
            x, y = e.x - grab["dx"], e.y - grab["dy"]
            grab["moved"] = True
            stage.coords(grab["piece"], x, y)
            guide(scene.slot_at(grab["piece"], x, y))

        def drop(e):
            if grab and grab["moved"]:
                p, x, y = grab["piece"], e.x - grab["dx"], e.y - grab["dy"]
                grab.clear()
                self.look(slots=scene.dropped(look, p, x, y))
            grab.clear()
        stage.bind("<Button-1>", press)
        stage.bind("<B1-Motion>", drag)
        stage.bind("<ButtonRelease-1>", drop)
        stage.tag_bind("piece", "<Enter>", lambda e: stage.configure(cursor="fleur"))
        stage.tag_bind("piece", "<Leave>", lambda e: stage.configure(cursor=""))

    def _note(self, page):
        look = self.cfg["widget"]
        self.title(page, "A line of my own", "A reminder, an intention, a name to pray for. It stays on this computer.")
        box, field = self.entry(page, 460, 46, look["note"], "Write it here", 16)
        box.pack(anchor="w")

        def keep(_=None):
            text = field.get().strip()[:80]
            self.page, self.args = "widget", ()
            self.look(note=text, note_on=bool(text))
        row = tk.Frame(page, bg=NIGHT)
        row.pack(anchor="w", pady=(self.px(14), 0))
        self.button(row, "Keep it", keep, 110, 42, on=True, radius=21).pack(side="left")
        self.button(row, "Cancel", lambda: self.go("widget"), 100, 42, fg=MUTED, radius=21).pack(side="left", padx=(self.px(10), 0))
        self.keys.update({"Escape": lambda: self.go("widget"), "Return": keep})
        field.focus_set()

    def _times(self, page):
        import weather
        from prayer import METHOD_NAMES
        look = self.cfg["widget"]
        self.button(page, "Back", lambda: self.go("widget"), 84, 34, size=13, radius=17).pack(anchor="w", pady=(0, self.px(14)))
        self.title(page, "City and prayer times", "For the next prayer, sehri and iftar, and the weather.")
        self.keys["Escape"] = lambda: self.go("widget")
        w = min(self.wide, 820)
        rows = [("City", "Its name is only used to find times and weather", ("city", None)),
                ("Fajr and Isha as in", "Choose what your mosque follows", ("method", METHOD_NAMES)),
                ("Asr", "Hanafi is later", ("hanafi", {True: "Hanafi", False: "Standard"})),
                ("Sehri and iftar", "In Ramadan they show from the night before", ("fasting", {"off": "Off", "ramadan": "In Ramadan", "always": "Every day"})),
                ("Degrees", "", ("fahrenheit", {False: "°C", True: "°F"}))]
        each = 58
        box = self.card(page, w, each * len(rows) + 8)
        box.pack(anchor="w")
        for i, (name, about, (key, options)) in enumerate(rows):
            y = 4 + each * i
            self.label(box, name, 14, bg=CARD).place(x=self.px(20), y=self.px(y + (20 if about else 29)), anchor="w")
            if about:
                self.label(box, about, 12, MUTED, bg=CARD).place(x=self.px(20), y=self.px(y + 40), anchor="w")
            if options:
                part = self.segments(box, options, look[key], lambda v, k=key: self.look(**{k: v}) if look["city"] or k != "fasting" or v == "off" else self.go("city", {k: v}),
                                     {"method": 520, "fasting": 300}.get(key, 180), CARD)
            else:
                name = look["city"]["name"] if look["city"] else "Choose a city"
                part = self.button(box, name if len(name) < 28 else name[:26] + "…", lambda: self.go("city", {}), 220, 34, size=13, radius=10, behind=CARD, fill=NIGHT)
            part.place(x=self.px(w - 20), y=self.px(y + each / 2), anchor="e")
            if i:
                tk.Frame(box, bg=LINE).place(x=self.px(20), y=self.px(y), height=1, width=self.px(w - 40))
        credit = self.label(page, "Times are worked out on this computer and can differ from your local timetable, so follow that. For care, sehri ends 3 minutes\n"
                            "before Fajr and iftar is 3 minutes after sunset. The internet is only used for your city and its weather, from Open-Meteo.com.",
                            12, MUTED, justify="left", cursor="hand2")
        credit.pack(anchor="w", pady=(self.px(16), 0))
        credit.bind("<Button-1>", lambda e: webbrowser.open(weather.SITE))

    # settings
    def _settings(self, page):
        import wallpaper_core as core
        cfg, today = self.cfg, dt.date.today()
        head = tk.Frame(page, bg=NIGHT)
        head.pack(fill="x", pady=(0, self.px(16)))
        self.label(head, "Settings", 34, font=self.serif).pack(side="left")
        w = min(self.wide, 940)

        def turn_to(t):
            self.tab = t
            self.again()
        self.segments(head, {"wallpaper": "Wallpaper", "noor": "Appearance and about"}, self.tab, turn_to, 340).pack(side="right", anchor="s")

        def hijri(o):
            _, m, d = core.to_hijri(today, o)
            return f"{d} {core.HIJRI_MONTHS[m - 1]}"
        offsets = sorted({-2, -1, 0, 1} | {int(cfg["hijri_offset"])})
        if self.tab == "wallpaper":
            rows = [
                ("Each day", "An ayah alone, or with a hadith below it",
                 ("show", {"ayah": "Ayah", "both": "Ayah and hadith", "turns": "By turns", "hadith": "Hadith"}, 440)),
                ("Language", "The published translations, with the Arabic as always", ("language", {"en": "English", "bn": "বাংলা"}, 180)),
                ("Letters", "For the English text", ("text_font", {"modern": "Modern", "elegant": "Elegant", "classic": "Classic"}, 270)),
                ("Text on the", "Your icons and widgets stay clear of it", ("text_side", {"auto": "Auto", "left": "Left", "centre": "Centre", "right": "Right"}, 340)),
                ("Short texts only", "Easier to read at a glance", ("long_texts", None, 0)),
                ("Arabic for hadith", "When a hadith is alone on the wallpaper", ("hadith_arabic", None, 0)),
                ("Hadith grade", "How authentic it is, such as sahih, below its reference", ("hadith_grade", None, 0)),
                ("Today's Hijri date", f"{hijri(-1)} in Bangladesh, {hijri(0)} in Saudi Arabia",
                 ("hijri_offset", {o: hijri(o) for o in offsets}, 94 * len(offsets))),
                ("Wallpapers follow my mood", "Soft light for anxious, warm sun for sad", ("photo_follows_mood", None, 0)),
                ("Soften photos", "A gentler finish for tender moods", ("soften_photos", None, 0)),
                ("Light follows the day", "Cool at dawn, warm at sunset, dark at night", ("light_follows_day", None, 0)),
            ]
        else:
            rows = [("Window", "The colours of Noor's own window", ("theme", THEME_NAMES, 270)),
                    ("Accent", "For what is chosen", ("accent", ACCENT_NAMES, 320))]
        each = min(58, (self.tall - 70 - 8) / len(rows)) if self.tab == "wallpaper" else 58
        box = self.card(page, w, each * len(rows) + 8)
        box.pack(anchor="w")
        for i, (name, about, (key, options, size)) in enumerate(rows):
            y = 4 + each * i
            self.label(box, name, 14, bg=CARD).place(x=self.px(20), y=self.px(y + each / 2 - 9), anchor="w")
            self.label(box, about, 12, MUTED, bg=CARD).place(x=self.px(20), y=self.px(y + each / 2 + 10), anchor="w")
            if key in ("theme", "accent"):
                part = self.segments(box, options, cfg[key], lambda v, k=key: self.recolour(**{k: v}), size, CARD)
            elif options:
                fonts = {"elegant": self.serif, "classic": "Marcellus", "modern": self.sans} if key == "text_font" else None
                part = self.segments(box, options, cfg[key], lambda v, k=key: self.setting(**{k: v}), size, CARD, fonts)
            else:
                on = bool(cfg[key]) != (key == "long_texts")
                part = self.switch(box, on, lambda k=key: self.setting(**{k: not self.cfg[k]}))
            part.place(x=self.px(w - 20), y=self.px(y + each / 2), anchor="e")
            if i:
                tk.Frame(box, bg=LINE).place(x=self.px(20), y=self.px(y), height=1, width=self.px(w - 40))
        if self.tab == "wallpaper":
            return
        self.label(page, f"Noor al-Qalb {engine.VERSION}", 27, font=self.serif).pack(anchor="w", pady=(self.px(26), 0))
        by = self.label(page, "An open-source project by SiF8 Labs. © 2026 Sadman Saqib Sifat. Free, no ads, no tracking.", 13, MUTED, cursor="hand2")
        by.bind("<Button-1>", lambda e: webbrowser.open(SITE))
        by.pack(anchor="w", pady=(self.px(2), self.px(14)))
        links = tk.Frame(page, bg=NIGHT)
        links.pack(anchor="w")
        for name, to in (("My folder", None), ("Source code", REPO), ("QuranEnc.com", "https://quranenc.com"), ("HadeethEnc.com", "https://hadeethenc.com"),
                         ("Riwaq", engine.RIWAQ)):
            self.button(links, name, (lambda t=to: webbrowser.open(t)) if to else lambda: desktop.open_folder(engine.HOME),
                        None, 36, size=13, fg=MUTED, radius=18).pack(side="left", padx=(0, self.px(8)))
        self.label(page, "The painted wallpapers and many others come from Riwaq, which gives them to everyone. Thank you.", 12, MUTED
                   ).pack(anchor="w", pady=(self.px(14), 0))
        if engine.FROZEN:
            self.button(page, "Uninstall Noor", self.ask_uninstall, 130, 34, size=13, fg=MUTED, radius=17).pack(anchor="w", side="bottom")

    def recolour(self, **new):
        self.cfg = engine.change_config(**new)
        use_colours(self.cfg["theme"], self.cfg["accent"])
        self.build()
        self.again()
        desktop.style_window(self.root, dark=self.cfg["theme"] != "day")

    def ask_uninstall(self):
        if desktop.HAS_INSTALLER:  # its uninstaller asks
            return self.uninstall(False)
        self.go("leave")

    def _leave(self, page):
        self.title(page, "Uninstall Noor?", "It stops changing your wallpaper and goes away. Today's wallpaper stays until you choose another.")
        for text, cmd in (("Uninstall, but keep my photos and settings", lambda: self.uninstall(False)),
                          ("Uninstall and delete my photos and settings too", lambda: self.uninstall(True)),
                          ("Cancel", lambda: self.go("settings"))):
            self.button(page, text, cmd, 420, 48, left=True).pack(anchor="w", pady=(0, self.px(10)))
        self.keys["Escape"] = lambda: self.go("settings")

    def uninstall(self, everything):
        try:
            engine.uninstall(everything)
        except OSError as e:
            self.again()
            return self.say(f"Couldn't uninstall from here: {e}", ok=False, stay=True)
        self.root.destroy()

    # ── actions ──
    def say(self, msg, ok=True, stay=False, quiet=False):
        if self.hide:
            self.root.after_cancel(self.hide)
            self.hide = None
        self.status.configure(text=msg, fg=RED if not ok else MUTED if quiet else GOLD)
        if not stay:
            self.hide = self.root.after(5000 if ok else 9000, lambda: self.status.configure(text=""))

    def work(self, job, done):
        """Run job() beside the window, then done(result or the error) in it."""
        def run():
            try:
                self.q.put((done, job(), None))
            except Exception as e:  # keep the window open and show what went wrong
                engine.setup_logging()
                engine.log.warning("window: %s: %s", type(e).__name__, e, exc_info=not isinstance(e, OSError))
                self.q.put((done, None, e))
        threading.Thread(target=run, daemon=True).start()

    def _poll(self):
        try:
            while True:
                done, result, error = self.q.get_nowait()
                done(result, error)
        except queue.Empty:
            pass
        self.root.after(80, self._poll)

    @staticmethod
    def _stamp():
        try:
            return (p := engine.current_image()) and p.stat().st_mtime_ns
        except OSError:
            return None

    def _look_again(self):
        """The engine made a wallpaper meanwhile: the first one, or a new day's."""
        if self.page == "today" and not self.busy and self._stamp() != self.showing:
            self.again()
        self.root.after(1000, self._look_again)

    def redraw(self, msg, finished="Done. Your wallpaper is set."):
        """Draw and set the wallpaper with the state and settings as they are now."""
        self.busy = True
        self.root.configure(cursor="watch")
        self.say(msg, stay=True)

        def done(_, error):
            self.busy = False
            self.root.configure(cursor="")
            if not self.full:
                self.again()
            self.say(f"Couldn't set the wallpaper: {error}" if error else finished, ok=not error)
        self.work(lambda: engine.apply(force=True), done)

    def change(self, msg, **new):
        self.state = engine.load_state(self.cfg)  # the engine may have started a new day meanwhile
        self.state.update(new)
        engine.save_state(self.state)
        self.redraw(msg)

    def pick(self, mood):
        self.change(f"Setting a wallpaper for “{LABELS[mood]}”…" if mood else "Setting a wallpaper…", mood=mood)

    def shuffle(self):
        self.change("Shuffling today's picks…", shuffle=int(engine.load_state(self.cfg)["shuffle"]) + 1)

    def new_photo(self):
        self.change("Choosing another photo…", photo=int(engine.load_state(self.cfg)["photo"]) + 1, bg_for=None)

    def setting(self, **new):
        self.cfg = engine.change_config(**new)
        self.redraw("Updating your wallpaper…")

    def _picks(self):
        picks = engine.current_picks(engine.load_state(self.cfg))
        if not picks:
            self.say("Pick a mood or shuffle first", ok=False)
        return picks

    def copy_text(self):
        if picks := self._picks():
            self.root.clipboard_clear()
            self.root.clipboard_append(engine.picks_text(picks, self.cfg["hadith_grade"]))
            self.root.update()
            self.say("Copied")

    def save_image(self):
        try:
            out = engine.save_copy()
            self.say(f"Saved as {out.name}")
            if engine.FROZEN:  # the folder is out of sight in the installed app, so show it
                desktop.open_folder(out.parent)
        except OSError as e:
            self.say(f"Couldn't save: {e.strerror}", ok=False)

    def read_more(self):
        if picks := self._picks():
            pages = [u for u in map(engine.source_url, picks) if u]
            for url in pages:
                webbrowser.open(url)
            if not pages:
                self.say("There is no page about this one")

    # photos
    def choose_source(self, which):
        st = engine.load_state(self.cfg)
        st["bg_for"] = None
        engine.save_state(st)
        self.setting(photos=which)

    def add_photos(self):
        files = filedialog.askopenfilenames(parent=self.root, title="Add photos", filetypes=[
            ("Photos", "*.jpg *.jpeg *.png *.webp *.bmp *.tif *.tiff"), ("All files", "*")])
        if not files:
            return
        self.busy = True
        self.say("Adding your photo…" if len(files) == 1 else f"Adding {len(files)} photos…", stay=True)

        def job():
            added, error = 0, None
            for f in files:
                try:
                    engine.add_photo(self.cfg, Path(f))
                    added += 1
                except ValueError as e:  # no room for more
                    error = str(e)
                    break
                except Exception as e:
                    engine.setup_logging()
                    engine.log.warning("could not add a photo: %s", e)
                    error = f"{Path(f).name} isn't a photo Noor can read"
            return added, error

        def done(result, crash):
            self.busy = False
            added, error = result or (0, str(crash))
            self.again()
            if not error:
                self.say("Added. Click it to use it now." if added == 1 else f"Added {added} photos. Click one to use it now.")
            else:
                self.say((f"Added {added}, but not all: " if added else "Couldn't add it: ") + error, ok=False)
        self.work(job, done)

    def mood_menu(self, p):
        moods = self.menu()
        self.mood_now = tk.StringVar(value=engine.mood_of(p) or "")
        for key, name in (("", "Any day and mood"), *LABELS.items()):
            moods.add_radiobutton(label=name, variable=self.mood_now, value=key, command=lambda k=key: self.keep_for(p, k or None))
        return moods

    def photo_menu(self, event, p, own):
        menu = self.menu()
        menu.add_command(label="Use it now", command=lambda: self.use_photo(p))
        liked = p in engine.favourites(self.cfg)
        menu.add_command(label="Take out of favourites" if liked else "Add to favourites", command=lambda: (self.like(p), self.again()))
        if own:
            menu.add_cascade(label="Show it for", menu=self.mood_menu(p))
            menu.add_command(label="Remove", command=lambda: self.remove_photo(p))
        elif (about := engine.about(p)).get("page"):
            menu.add_separator()
            menu.add_command(label="Where it is from" if about["by"] == "Unknown" else f"By {about['by']}", command=lambda: webbrowser.open(about["page"]))
        menu.tk_popup(event.x_root, event.y_root)

    def use_photo(self, p):
        st = engine.load_state(self.cfg)
        engine.use_photo(self.cfg, st, p, dt.date.today())
        engine.save_state(st)
        self.redraw("Setting your wallpaper…")

    def keep_for(self, p, mood):
        try:
            liked = p in engine.favourites(self.cfg)
            to = engine.move_photo(self.cfg, p, mood)
            if liked:
                engine.set_favourite(self.cfg, p, False)
                self.cfg = engine.set_favourite(self.cfg, to, True)
        except (OSError, ValueError) as e:
            return self.say(f"Couldn't move it: {e}", ok=False)
        st = engine.load_state(self.cfg)
        if st.get("bg") == engine._name(self.cfg, p):
            st["bg"] = engine._name(self.cfg, to)
            engine.save_state(st)
        self.list = [to if q == p else q for q in self.list]
        self.again()
        self.say(f"It will come up when you pick {LABELS[mood]}" if mood else "It can come up on any day")

    def remove_photo(self, p):
        try:
            copy = engine.remove_photo(self.cfg, p)
        except OSError as e:
            return self.say(f"Couldn't remove it: {e.strerror}", ok=False)
        if self.cfg["photos"] == "mine" and not engine.my_photos(self.cfg):
            engine.change_config(photos="both")
        self.go("wallpapers")
        self.say("Removed. Your original is still where it was." if copy else "Moved to “removed photos” in your Noor folder")

    # widget
    def look(self, **new):
        self.cfg = engine.change_config(widget=new)
        self.again()
        try:
            engine.start_widget(self.cfg)
        except Exception as e:
            engine.setup_logging()
            engine.log.exception("could not start the widget")
            self.say(f"Couldn't start the widget: {e}", ok=False)

    def fetch_weather(self, city):
        import weather
        if self.weather_asked == city["place"]:
            return
        self.weather_asked = city["place"]

        def done(_, error):
            self.weather_asked = "failed" if error else None
            if error:
                self.say("Couldn't get the weather. It will try again.", ok=False)
            if self.page == "widget":
                self.again()
        self.work(lambda: weather.refresh(city), done)

    def _city(self, page, then):
        """A name to search for, then the places with that name."""
        import weather
        turn = self.turn
        back = "times" if not then else "widget"
        self.title(page, "Which city?", "Its name is sent to Open-Meteo.com to find it. This computer's own location is never read.")
        row = tk.Frame(page, bg=NIGHT)
        row.pack(anchor="w")
        box, name = self.entry(row, 440, 44, "", "Dhaka", 16)
        box.pack(side="left")
        found = tk.Frame(page, bg=NIGHT)

        def choose(c):
            self.weather_asked = None
            self.page, self.args = back, ()
            self.look(city=c, **then)

        def done(cities, error):
            if turn != self.turn:
                return
            if error:
                return self.say("Couldn't reach the city search. Are you online?", ok=False)
            if not cities:
                return self.say(f"No city called {name.get().strip()}. Try its English name.", ok=False)
            self.say("")
            for w in found.winfo_children():
                w.destroy()
            for c in cities:
                self.button(found, c["place"][:60], lambda c=c: choose(c), 440, 40, left=True).pack(pady=(0, self.px(8)))

        def search():
            text = name.get()
            if text.strip():
                self.say(f"Looking for {text.strip()}…", stay=True)
                self.work(lambda: weather.search(text), done)
        self.button(row, "Search", search, 110, 44, on=True).pack(side="left", padx=(self.px(10), 0))
        self.button(row, "Cancel", lambda: self.go(back), 100, 44, fg=MUTED).pack(side="left", padx=(self.px(10), 0))
        found.pack(anchor="w", pady=(self.px(18), 0))
        self.keys.update({"Escape": lambda: self.go(back), "Return": search})
        name.focus_set()


def main():
    engine.start_in_background()
    App().root.mainloop()


if __name__ == "__main__":
    main()
