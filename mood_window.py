"""Noor al-Qalb: the window. Today (moods), Photos, Widget and Settings. Every change shows on the
wallpaper at once. Plain Tk, with rounded shapes and icons drawn by Pillow."""
from __future__ import annotations

import datetime as dt
import queue
import sys
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog
from urllib.parse import quote

from PIL import Image, ImageDraw, ImageOps, ImageTk

import desktop
import engine
from icons import icon

ROOT = Path(__file__).resolve().parent

NIGHT = "#0d1729"
SIDE = "#0a1220"
CARD = "#17243c"
HOVER = "#21314f"
LINE = "#2a3b5c"
GOLD = "#d8b670"
GOLD_HOVER = "#e6c98a"
TEXT = "#f4f0e6"
MUTED = "#9aa3b2"
RED = "#e08a8a"

LABELS = {
    "anxious": "Anxious", "sad": "Sad", "angry": "Angry", "lonely": "Lonely",
    "unmotivated": "Unmotivated", "overwhelmed": "Overwhelmed",
    "rizq": "Worried about rizq", "grateful": "Grateful", "hopeful": "Hopeful", "driven": "Driven",
}
FONTS = [ROOT / "fonts" / f for f in ("CormorantGaramond-Medium.ttf", "Inter-Regular.ttf", "Inter-SemiBold.ttf",
                                  "TiroBangla-Regular.ttf")]  # the last for the word বাংলা
WIDTH, HEIGHT, SIDE_W, PAD = 960, 700, 176, 32
INNER = WIDTH - SIDE_W - 2 * PAD  # 720
SITE = "https://sif8.com"
REPO = "https://github.com/sadmansaq1b/noor-al-qalb"


class App:
    def __init__(self):
        desktop.prepare()
        desktop.load_fonts(FONTS)  # for this process only, nothing is installed
        self.root = root = tk.Tk(className="noor-al-qalb")
        root.withdraw()
        # sizes are in 96 dpi pixels times k; a window that wouldn't fit the screen is made smaller
        self.k = min(max(1.0, root.winfo_fpixels("1i") / 96), (root.winfo_screenheight() - 90) / HEIGHT,
                     root.winfo_screenwidth() / WIDTH)
        root.title("Noor al-Qalb")
        root.configure(bg=NIGHT)
        try:
            if sys.platform == "win32":
                root.iconbitmap(default=str(ROOT / "packaging" / "noor.ico"))
            elif sys.platform != "darwin":  # a Mac app takes its icon from the bundle
                self.icon = tk.PhotoImage(file=str(ROOT / "packaging" / "noor.png"))
                root.iconphoto(True, self.icon)
        except tk.TclError:
            pass
        root.resizable(False, False)
        W, H = self.px(WIDTH), self.px(HEIGHT)
        root.geometry(f"{W}x{H}+{(root.winfo_screenwidth() - W) // 2}+{max(0, (root.winfo_screenheight() - H) // 2 - 20)}")
        root.bind("<Escape>", lambda e: root.destroy())
        from tkinter import font as tkfont
        fams = tkfont.families(root)
        self.serif = next((f for f in fams if f.startswith("Cormorant Garamond")), "Georgia")
        self.sans = "Inter" if "Inter" in fams else "Segoe UI"
        self.bold = "Inter SemiBold" if "Inter SemiBold" in fams else self.sans

        self.cfg = engine.load_config()
        self.busy = False
        self.images = {}  # drawn shapes and icons, by what they are
        self.photos = {}  # small copies of photos, by file and time
        self.ready = set()  # which of them are there, by file and size
        self.q: queue.Queue = queue.Queue()
        self.hide = None
        self.turn = 0  # goes up with every page, so late work for an old one is dropped
        self.weather_asked = None
        self.view, self.place = "both", 0  # which photos are listed, and how far down

        side = tk.Frame(root, bg=SIDE, width=self.px(SIDE_W), height=H)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        logo = Image.open(ROOT / "packaging" / "noor.png").convert("RGBA").resize((self.px(64),) * 2, Image.LANCZOS)
        self.logo = ImageTk.PhotoImage(Image.alpha_composite(Image.new("RGBA", logo.size, SIDE), logo).convert("RGB"))
        tk.Label(side, image=self.logo, bg=SIDE).pack(pady=(self.px(24), self.px(4)))
        self.label(side, "Noor", 26, font=self.serif, bg=SIDE).pack(pady=(0, self.px(22)))
        self.nav = tk.Frame(side, bg=SIDE)
        self.nav.pack()
        self.main = tk.Frame(root, bg=NIGHT, width=W - self.px(SIDE_W), height=H)
        self.main.pack(side="left", fill="both", expand=True)
        self.main.pack_propagate(False)
        self.status = self.label(self.main, "", 13, MUTED)
        self.status.pack(side="bottom", pady=(0, self.px(12)))
        self.body = None
        self.go("today")
        root.deiconify()
        root.update_idletasks()
        desktop.style_window(root)
        root.lift()
        root.attributes("-topmost", True)
        root.after(300, lambda: root.attributes("-topmost", False))
        root.focus_force()
        root.after(100, self._poll)
        root.after(1000, self._look_again)

    # ── small parts ──
    def px(self, n) -> int:
        return round(n * self.k)

    def font(self, size, family=None):
        return (family or self.sans, -self.px(size))  # negative: in pixels, the same on every system

    def label(self, parent, text, size, fg=TEXT, font=None, bg=NIGHT, **kw):
        return tk.Label(parent, text=text, bg=bg, fg=fg, font=self.font(size, font), bd=0, padx=0, pady=0, **kw)

    def _round(self, im, radius, behind):
        mask = Image.new("L", (im.width * 3, im.height * 3))
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, im.width * 3 - 1, im.height * 3 - 1], self.px(radius) * 3, fill=255)
        return Image.composite(im, Image.new("RGB", im.size, behind), mask.resize(im.size, Image.BOX))

    def shape(self, w, h, fill, outline=None, behind=NIGHT, radius=12, pic=None, pic_colour=None):
        """A rounded box, w by h real pixels, perhaps with an icon at its left or, with radius
        "tab", in its middle."""
        key = (w, h, fill, outline, behind, radius, pic, pic_colour)
        if key not in self.images:
            im = Image.new("RGB", (w * 3, h * 3), behind)
            ImageDraw.Draw(im).rounded_rectangle([0, 0, w * 3 - 1, h * 3 - 1], self.px(radius) * 3, fill=fill,
                                                 outline=outline, width=self.px(1) * 3 if outline else 0)
            im = im.resize((w, h), Image.LANCZOS)
            if pic:
                p = icon(pic, self.px(20), *([Image.new("RGB", (1, 1), pic_colour).getpixel((0, 0))] * 2 if pic_colour else []))
                im.paste(p, (self.px(14), (h - p.height) // 2), p)
            self.images[key] = ImageTk.PhotoImage(im)
        return self.images[key]

    def button(self, parent, text, cmd, w, h=40, pic=None, on=False, size=14, behind=NIGHT, fill=CARD, fg=TEXT, left=False,
               radius=12):
        """A rounded button w by h; gold when it is on."""
        W, H = self.px(w), self.px(h)
        fg = NIGHT if on else fg
        look = [self.shape(W, H, c, None, behind, radius, pic, NIGHT if on else None)
                for c in ((GOLD, GOLD_HOVER) if on else (fill, HOVER))]
        b = tk.Label(parent, image=look[0], text=text, compound="center", bg=behind, fg=fg, cursor="hand2", bd=0, padx=0, pady=0,
                     font=self.font(size, self.bold if on else self.sans))
        if left or pic:  # the words next to the icon, not in the middle of the button
            b.configure(text="")
            word = tk.Label(b, text=text, bg=GOLD if on else fill, fg=fg, font=b.cget("font"), cursor="hand2", bd=0, padx=0, pady=0)
            word.place(x=self.px(44 if pic else 14), rely=0.5, anchor="w")
        else:
            word = None

        def paint(i):
            b.configure(image=look[i])
            if word:
                word.configure(bg=((GOLD, GOLD_HOVER) if on else (fill, HOVER))[i])
        for part in filter(None, (b, word)):
            part.bind("<Enter>", lambda e: self.busy or paint(1))
            part.bind("<Leave>", lambda e: paint(0))
            part.bind("<Button-1>", lambda e: self.busy or cmd())
        return b

    def segments(self, parent, options: dict, now, done, w, behind=NIGHT):
        """A few choices side by side, one of them gold."""
        f = tk.Frame(parent, bg=behind)
        each = (w - 6 * (len(options) - 1)) / len(options)
        for i, (key, name) in enumerate(options.items()):
            self.button(f, name, lambda k=key: k == now or done(k), each, 34, on=key == now, size=13, behind=behind,
                        fill=CARD if behind == NIGHT else LINE, radius=10).grid(row=0, column=i, padx=(0 if i == 0 else self.px(6), 0))
        return f

    def switch(self, parent, on, cmd, behind=CARD):
        w, h = self.px(44), self.px(24)
        key = ("switch", on, behind)
        if key not in self.images:
            im = Image.new("RGB", (w * 3, h * 3), behind)
            d = ImageDraw.Draw(im)
            d.rounded_rectangle([0, 0, w * 3 - 1, h * 3 - 1], h * 1.5, fill=GOLD if on else LINE)
            r, x = h * 1.15, (w * 3 - h * 1.5) if on else h * 1.5
            d.ellipse([x - r, h * 1.5 - r, x + r, h * 1.5 + r], fill=NIGHT if on else MUTED)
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

    @staticmethod
    def cut(path: Path, w, h):
        with Image.open(path) as im:
            im.draft("RGB", (w * 2, h * 2))  # a big photo is read at a smaller size, which is much faster
            return ImageOps.fit(im.convert("RGB"), (w, h), Image.BILINEAR if im.width > w * 4 else Image.LANCZOS)

    def small(self, path: Path, w, h, radius=14, behind=NIGHT, over=None, cut=None):
        """A photo cut to w by h real pixels."""
        key = (str(path), path.stat().st_mtime_ns, w, h)
        if over is None and key in self.photos:
            return self.photos[key]
        im = cut or self.cut(path, w, h)
        if over:
            over(im)
        out = ImageTk.PhotoImage(self._round(im, radius, behind))
        if over is None:
            self.photos[key] = out
            self.ready.add((str(path), w, h))
        return out

    # ── pages ──
    def go(self, name):
        self.page = name
        self.turn += 1
        self.cfg = engine.load_config()
        self.state = engine.load_state(self.cfg)
        for w in self.nav.winfo_children():
            w.destroy()
        for key, word in (("today", "Today"), ("photos", "Photos"), *([("widget", "Widget")] if desktop.HAS_WIDGET else []),
                          ("settings", "Settings")):
            here = key == name
            self.button(self.nav, word, lambda k=key: self.go(k), SIDE_W - 28, 42, pic=key, behind=SIDE,
                        fill=CARD if here else SIDE, fg=TEXT if here else MUTED).pack(pady=self.px(3))
        old = self.body
        self.body = tk.Frame(self.main, bg=NIGHT, width=self.px(INNER), height=self.px(HEIGHT - 28 - 36))
        self.body.pack_propagate(False)
        getattr(self, f"_{name}")(self.body)
        self.body.place(x=self.px(PAD), y=self.px(28))  # drawn before the old one goes, so nothing flashes
        self.root.update_idletasks()
        if old:
            old.destroy()

    def again(self):
        self.go(self.page)

    def title(self, page, text, about):
        self.label(page, text, 32, font=self.serif).pack(anchor="w")
        self.label(page, about, 13, MUTED).pack(anchor="w", pady=(self.px(2), self.px(18)))

    def section(self, page, text, top=0):
        self.label(page, text, 13, GOLD, self.bold).pack(anchor="w", pady=(self.px(top), self.px(8)))

    def _today(self, page):
        import wallpaper_core as core
        hy, hm, hd = core.to_hijri(dt.date.today(), int(self.cfg["hijri_offset"]))
        self.title(page, "How is your heart today?", f"{dt.date.today():%A}  ·  {hd} {core.HIJRI_MONTHS[hm - 1]} {hy}")
        top = tk.Frame(page, bg=NIGHT)
        top.pack(fill="x")
        w, h = 480, 270
        self.showing = self._stamp()
        image = engine.current_image() or next(iter(engine.list_backgrounds(self.cfg)), None)
        pic = tk.Label(top, bg=NIGHT, bd=0)
        try:
            pic.configure(image=self.small(image, self.px(w), self.px(h), 18))
        except (OSError, AttributeError):  # none yet, or being written this moment
            pic.configure(image=self.shape(self.px(w), self.px(h), CARD, radius=18))
        pic.pack(side="left")
        if photo := engine.find_photo(self.cfg, self.state.get("bg")):
            size = self.px(44)
            spot = tk.Canvas(pic, width=size, height=size, highlightthickness=0, bd=0, cursor="hand2")
            spot.place(x=self.px(w) - size - self.px(8), y=self.px(8))
            spot.create_image(self.px(8) + size - self.px(w), -self.px(8), image=pic.cget("image"), anchor="nw")

            def paint():
                spot.delete("heart")
                spot.create_image(0, 0, image=self.heart(size, photo in engine.favourites(self.cfg)), anchor="nw", tags="heart")
            paint()
            spot.bind("<Button-1>", lambda e: self.busy or (self.like(photo), paint()))
        side = tk.Frame(top, bg=NIGHT)
        side.pack(side="right", fill="y")
        for i, (text, name, cmd) in enumerate((("Shuffle", "shuffle", self.shuffle), ("New photo", "photos", self.new_photo),
                                               ("Copy text", "copy", self.copy_text), ("Save image", "save", self.save_image),
                                               ("Read more", "read", self.read_more))):
            self.button(side, text, cmd, INNER - w - 20, 46, pic=name, on=i == 0).pack(pady=(0 if i == 0 else self.px(10), 0))
        grid = tk.Frame(page, bg=NIGHT)
        grid.pack(anchor="w", pady=(self.px(20), 0))
        each = (INNER - 30) / 4
        for i, (m, name) in enumerate([*LABELS.items(), (None, "No mood")]):
            on = self.state["mood"] == m
            wide = m is None
            self.button(grid, name, lambda m=m: self.pick(m), each * 2 + 10 if wide else each, 42, on=on,
                        fg=MUTED if wide else TEXT).grid(row=i // 4, column=i % 4, columnspan=2 if wide else 1,
                                                         padx=(0 if i % 4 == 0 else self.px(10), 0), pady=(0, self.px(10)))

    def _photos(self, page):
        n = len(engine.noor_photos(self.cfg))
        self.title(page, "Photos", f"{n} come with Noor. Add your own too: Noor keeps a copy, and your originals aren't changed.")
        names = {"both": "All", "favourites": "Favourites", "mine": "My photos", "noor": "Noor's", **{f"kind:{k}": v for k, v in engine.KINDS.items()}}
        chips = tk.Frame(page, bg=NIGHT)
        chips.pack(anchor="w")
        each = (INNER - 7 * 6) / 8
        for i, (key, name) in enumerate(names.items()):
            self.button(chips, name, lambda k=key: k == self.view or self.look_at(k), each, 30, on=key == self.view, size=12, radius=15
                        ).grid(row=i // 8, column=i % 8, padx=(0 if i % 8 == 0 else self.px(6), 0), pady=(0, self.px(6)))
        photos = engine.photos_in(self.cfg, self.view)
        row = tk.Frame(page, bg=NIGHT)
        row.pack(fill="x", side="bottom", pady=(self.px(8), 0))
        self.button(row, "Add photos", self.add_photos, 150, 38, pic="add").pack(side="left")
        if self.cfg["photos"] == self.view:
            self.label(row, "Your daily wallpaper comes from these", 13, GOLD).pack(side="right")
        elif photos:
            self.button(row, "Use these every day", lambda: self.choose_source(self.view), 190, 38, on=True).pack(side="right")
        if not photos:
            self.label(page, "Click the heart on a photo to keep it here." if self.view == "favourites" else
                       "You haven't added any photos yet." if self.view == "mine" else "No photos here yet.",
                       14, MUTED).pack(pady=(self.px(140), 0))
            return
        view = tk.Canvas(page, bg=NIGHT, highlightthickness=0, bd=0)
        view.pack(fill="both", expand=True, pady=(self.px(8), 0))
        gap, w, h = 12, (INNER - 36) / 4, 100
        W, H, step = self.px(w), self.px(h), self.px(h + gap)
        rows = (len(photos) + 3) // 4
        liked = set(engine.favourites(self.cfg))
        view.configure(scrollregion=(0, 0, self.px(INNER), rows * step), yscrollincrement=self.px(40))
        page.update_idletasks()
        seen, turn, waiting, reading = set(), self.turn, [], {}
        empty = self.shape(W, H, CARD, radius=14)
        R = self.px(30)

        def heart(i, x, y):
            view.delete(f"heart{i}")
            if photos[i] in liked:
                view.create_image(x + W - R, y, image=self.heart(R, True), anchor="nw", tags=(f"heart{i}", "heart"))

        def show(i, cut=None):
            p, x, y, tag = photos[i], self.px((i % 4) * (w + gap)), (i // 4) * step, f"photo{i}"
            try:
                im = self.small(p, W, H, cut=cut)
            except Exception:  # not a picture after all, or gone
                im = empty
            view.itemconfigure(tag, image=im)
            if (m := engine.mood_of(p)) and p in own:
                view.create_image(x + self.px(8), y + H - self.px(8), anchor="sw", tags=f"word{i}",
                                  image=self.shape(self.px(12 + 7.2 * len(LABELS[m])), self.px(22), NIGHT, behind=NIGHT, radius=0))
                view.create_text(x + self.px(8 + 6 + 3.6 * len(LABELS[m])), y + H - self.px(19), text=LABELS[m], fill=TEXT,
                                 font=self.font(11, self.bold), tags=f"word{i}")
            heart(i, x, y)

        def read(i, p):  # on another thread, so nothing of the window may be touched here
            try:
                reading[i] = self.cut(p, W, H)
            except Exception:
                reading[i] = False

        def fill():  # only what is in sight and the rows next to it, three at a time
            if turn != self.turn or not view.winfo_exists():
                return
            for i in [i for i, cut in reading.items() if cut is not None]:
                show(i, reading.pop(i) or None)
            top = int(view.canvasy(0) // step)
            near = range(max(0, top - 1) * 4, min(len(photos), (top + view.winfo_height() // step + 3) * 4))
            todo = sorted((i for i in near if i not in seen), key=lambda i: i < top * 4)  # the row above comes last
            for i in [i for i in todo if (str(photos[i]), W, H) in self.ready]:
                seen.add(i)
                todo.remove(i)
                show(i)
            for i in todo[:3 - len(reading)]:
                seen.add(i)
                reading[i] = None
                threading.Thread(target=read, args=(i, photos[i]), daemon=True).start()
            if reading:
                waiting[:] = [view.after(8, fill)]
            else:
                waiting.clear()

        def look():
            self.place = view.yview()[0]
            if not waiting:
                fill()

        def wheel(e):
            if rows * step > view.winfo_height():
                view.yview_scroll(-2 if getattr(e, "delta", 0) > 0 or e.num == 4 else 2, "units")
                look()
        for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            view.bind(ev, wheel)
        for key, by in (("<Prior>", -1), ("<Next>", 1)):
            view.bind(key, lambda e, by=by: (view.yview_scroll(by, "pages"), look()))
        view.focus_set()

        def at(e):
            """The photo under the mouse, and whether the mouse is on its heart."""
            x, y = e.x, int(view.canvasy(e.y))
            i = y // step * 4 + min(3, int(x / self.px(w + gap)))
            x, y = x - self.px((i % 4) * (w + gap)), y % step
            return (i, x > W - R and y < R) if 0 <= i < len(photos) and x < W and y < H else (None, False)

        def move(e):
            i, _ = at(e)
            view.configure(cursor="" if i is None else "hand2")
            view.delete("over")
            if i is not None and photos[i] not in liked:
                view.create_image(self.px((i % 4) * (w + gap)) + W - R, i // 4 * step, image=self.heart(R, False), anchor="nw", tags="over")

        def click(e):
            i, on_heart = at(e)
            if i is None or self.busy:
                return
            if on_heart:
                self.like(photos[i])
                liked.symmetric_difference_update([photos[i]])
                heart(i, self.px((i % 4) * (w + gap)), i // 4 * step)
                move(e)
            else:
                self.photo_menu(e, photos[i], photos[i] in own)
        own = set(engine.my_photos(self.cfg))
        view.bind("<Motion>", move)
        view.bind("<Leave>", lambda e: view.delete("over"))
        view.bind("<Button-1>", click)
        for i in range(len(photos)):
            view.create_image(self.px((i % 4) * (w + gap)), (i // 4) * step, image=empty, anchor="nw", tags=f"photo{i}")
        view.yview_moveto(self.place)
        fill()

    def look_at(self, which):
        self.view, self.place = which, 0
        self.again()

    def heart(self, size, on):
        """A heart to put on a photo, on a dark round spot."""
        key = ("heart", size, on)
        if key not in self.images:
            im = Image.new("RGBA", (size * 4, size * 4))
            ImageDraw.Draw(im).ellipse([size * .6, size * .6, size * 3.4, size * 3.4], fill=(10, 18, 32, 190))
            im = im.resize((size, size), Image.BOX)
            p = icon("heart", round(size * .46), (216, 182, 112) if on else (244, 240, 230), fill=on)
            im.alpha_composite(p, ((size - p.width) // 2, (size - p.height) // 2))
            self.images[key] = ImageTk.PhotoImage(im)
        return self.images[key]

    def like(self, p):
        on = p not in engine.favourites(self.cfg)
        self.cfg = engine.set_favourite(self.cfg, p, on)
        self.say("Added to your favourites" if on else "Taken out of your favourites")

    def _widget(self, page):
        import weather
        import widget
        look = self.cfg["widget"]
        self.title(page, "Time and prayer", "On your desktop, behind your windows. Drag it anywhere. Double-click it to open Noor.")
        top = tk.Frame(page, bg=NIGHT)
        top.pack(fill="x")
        w, h = 430, 222
        now = weather.latest(look["city"]) if widget.shows_weather(look) else None

        def over(im):
            pic = widget.draw(look, dt.datetime.now(), int(self.cfg["hijri_offset"]), now, self.k * 1.0,
                              waiting=self.weather_asked != "failed")
            pic.thumbnail((im.width - 20, im.height - 20), Image.LANCZOS)
            im.paste(pic, ((im.width - pic.width) // 2, (im.height - pic.height) // 2), pic)
        back = engine.find_photo(self.cfg, self.state.get("bg")) or next(iter(engine.list_backgrounds(self.cfg)), None)
        try:
            self.stage = self.small(back, self.px(w), self.px(h), 18, over=over)
        except (OSError, AttributeError):
            im = Image.new("RGB", (self.px(w), self.px(h)), LINE)
            over(im)
            self.stage = ImageTk.PhotoImage(self._round(im, 18, NIGHT))
        tk.Label(top, image=self.stage, bg=NIGHT, bd=0).pack(side="left")

        rows = self.card(top, INNER - w - 20, h)
        rows.pack(side="right")

        def fast(when):
            if when != "off" and not look["city"]:
                return self.ask_city(fasting=when)
            self.look(fasting=when)
            if when == "ramadan" and not widget.fasting_line({**look, "fasting": when}, dt.datetime.now(), int(self.cfg["hijri_offset"])):
                self.say("Sehri and iftar will show from the night before Ramadan")

        def flip(key):
            on = [k for k in ("time", "date", "hijri", "prayer", "ramadan", "weather")
                  if look[k] and (look["city"] or k not in ("prayer", "weather"))]
            if key in ("prayer", "weather") and not look["city"]:
                return self.ask_city(**{key: True})
            if on == [key]:
                return self.say("Keep at least one of these on")
            self.look(**{key: key not in on})
        items = [("Show on my desktop", look["on"], lambda: self.look(on=not look["on"])),
                 ("Time", look["time"], lambda: flip("time")), ("Date", look["date"], lambda: flip("date")),
                 ("Hijri date", look["hijri"], lambda: flip("hijri")),
                 ("Next prayer", widget.shows_prayer(look), lambda: flip("prayer")),
                 ("Days to Ramadan", look["ramadan"], lambda: flip("ramadan")),
                 ("Weather", widget.shows_weather(look), lambda: flip("weather"))]
        for i, (name, on, cmd) in enumerate(items):
            y = self.px(21 + i * 30)
            self.label(rows, name, 14, TEXT, self.bold if i == 0 else None, CARD).place(x=self.px(18), y=y, anchor="w")
            self.switch(rows, on, cmd).place(x=self.px(INNER - w - 20 - 18), y=y, anchor="e")
            if i:
                tk.Frame(rows, bg=LINE).place(x=self.px(18), y=y - self.px(15), height=1, width=self.px(INNER - w - 56))

        box = tk.Frame(page, bg=NIGHT)
        box.pack(fill="x", pady=(self.px(16), 0))
        col = (INNER - 20) / 2

        def pick(row, column, name, key, options, done=None):
            f = tk.Frame(box, bg=NIGHT)
            f.grid(row=row, column=column, sticky="w", padx=(0, self.px(20) if column == 0 else 0), pady=(0, self.px(9)))
            self.label(f, name, 13, MUTED).pack(anchor="w", pady=(0, self.px(5)))
            self.segments(f, options, look[key], done or (lambda v: self.look(**{key: v})), col).pack()
        pick(0, 0, "Back", "back", {"clear": "Clear", "glass": "Glass", "solid": "Solid"})
        pick(0, 1, "Text", "colour", {"cream": "Cream", "gold": "Gold", "white": "White"})
        pick(1, 0, "Size", "size", {"s": "Small", "m": "Medium", "l": "Large"})
        pick(2, 0, "Sehri and iftar", "fasting", {"off": "Off", "ramadan": "In Ramadan", "always": "Every day"}, fast)
        prayers = widget.shows_prayer(look) or widget.shows_fasting(look)
        if widget.shows_prayer(look):
            pick(2, 1, "Asr", "hanafi", {True: "Hanafi", False: "Standard"})
        if widget.shows_weather(look) or prayers:
            f = tk.Frame(box, bg=NIGHT)
            f.grid(row=1, column=1, sticky="w", pady=(0, self.px(9)))
            degrees = widget.shows_weather(look)
            self.label(f, "City and degrees" if degrees else "City", 13, MUTED).pack(anchor="w", pady=(0, self.px(5)))
            line = tk.Frame(f, bg=NIGHT)
            line.pack()
            name = look["city"]["name"]
            self.button(line, name if len(name) < 24 else name[:22] + "…", self.ask_city, col - (126 if degrees else 0), 34, size=13, radius=10).pack(side="left")
            if degrees:
                self.segments(line, {False: "°C", True: "°F"}, look["fahrenheit"], lambda v: self.look(fahrenheit=v), 120).pack(side="left", padx=(self.px(6), 0))
        if prayers:
            from prayer import METHOD_NAMES
            f = tk.Frame(page, bg=NIGHT)
            f.pack(fill="x", pady=(0, self.px(12)))
            self.label(f, "Fajr and Isha as in", 13, MUTED).pack(anchor="w", pady=(0, self.px(6)))
            self.segments(f, METHOD_NAMES, look["method"], lambda v: self.look(method=v), INNER).pack(anchor="w")
        credit = self.label(page, "Times are worked out on this computer and can differ from your local timetable, so follow that. For care, sehri ends 3 minutes\n"
                            "before Fajr and iftar is 3 minutes after sunset. "
                            "The internet is only used for your city and its weather, from Open-Meteo.com.", 11, MUTED, justify="left", cursor="hand2")
        credit.pack(anchor="w")
        credit.bind("<Button-1>", lambda e: webbrowser.open(weather.SITE))
        if widget.shows_weather(look) and now is None and self.weather_asked != "failed":
            self.fetch_weather(look["city"])

    def _settings(self, page):
        import wallpaper_core as core
        self.title(page, "Settings", f"Noor al-Qalb {engine.VERSION}")
        cfg, today = self.cfg, dt.date.today()

        def hijri(o):
            _, m, d = core.to_hijri(today, o)
            return f"{d} {core.HIJRI_MONTHS[m - 1]}"
        offsets = sorted({-2, -1, 0, 1} | {int(cfg["hijri_offset"])})
        rows = [
            ("Each day", "Both, or an ayah one day and a hadith the next",
             ("show", {"both": "Both", "turns": "By turns", "ayah": "Ayah", "hadith": "Hadith"})),
            ("Language", "The published translations, with the Arabic as always",
             ("language", {"en": "English", "bn": "বাংলা"})),
            ("Arabic for hadith", "When a hadith is alone on the wallpaper", ("hadith_arabic", None)),
            ("Hadith grade", "How authentic it is, such as sahih, below its reference", ("hadith_grade", None)),
            ("Short texts only", "Easier to read at a glance", ("long_texts", None)),
            ("Text on the", "Your icons stay clear on the other side", ("text_side", {"left": "Left", "right": "Right"})),
            ("Today's Hijri date", f"{hijri(-1)} in Bangladesh, {hijri(0)} in Saudi Arabia",
             ("hijri_offset", {o: hijri(o) for o in offsets})),
            ("Photos follow my mood", "Soft light for anxious, warm sun for sad", ("photo_follows_mood", None)),
            ("Soften photos", "A gentler finish for tender moods", ("soften_photos", None)),
            ("Light follows the day", "Cool at dawn, warm at sunset, dark at night", ("light_follows_day", None)),
        ]
        each = 44
        box = self.card(page, INNER, each * len(rows) + 8)
        box.pack()
        for i, (name, about, (key, options)) in enumerate(rows):
            y = 4 + each * i
            self.label(box, name, 14, bg=CARD).place(x=self.px(20), y=self.px(y + 16), anchor="w")
            self.label(box, about, 12, MUTED, bg=CARD).place(x=self.px(20), y=self.px(y + 34), anchor="w")
            if options:
                w = {"show": 340, "text_side": 180, "language": 180, "hijri_offset": 94 * len(options)}[key]
                part = self.segments(box, options, cfg[key], lambda v, k=key: self.setting(**{k: v}), w, CARD)
            else:
                on = bool(cfg[key]) != (key == "long_texts")
                part = self.switch(box, on, lambda k=key: self.setting(**{k: not self.cfg[k]}))
            part.place(x=self.px(INNER - 20), y=self.px(y + each / 2), anchor="e")
            if i:
                tk.Frame(box, bg=LINE).place(x=self.px(20), y=self.px(y), height=1, width=self.px(INNER - 40))
        links = tk.Frame(page, bg=NIGHT)
        links.pack(anchor="w", pady=(self.px(16), 0))
        for i, (name, to) in enumerate((("My folder", None), ("Source code", REPO), ("QuranEnc.com", "https://quranenc.com"),
                                        ("HadeethEnc.com", "https://hadeethenc.com"))):
            self.button(links, name, (lambda t=to: webbrowser.open(t)) if to else lambda: desktop.open_folder(engine.HOME),
                        (INNER - 30) / 4, 38, size=13, fg=MUTED).pack(side="left", padx=(0 if i == 0 else self.px(10), 0))
        foot = tk.Frame(page, bg=NIGHT)
        foot.pack(fill="x", pady=(self.px(12), 0))
        by = self.label(foot, "An open-source project by SiF8 Labs. © 2026 Sadman Saqib Sifat. Free, no ads, no tracking.", 12,
                        MUTED, cursor="hand2")
        by.bind("<Button-1>", lambda e: webbrowser.open(SITE))
        by.pack(side="left")
        if engine.FROZEN:
            self.button(foot, "Uninstall Noor", self.ask_uninstall, 120, 28, size=12, fill=NIGHT, fg=MUTED).pack(side="right")

    def ask_uninstall(self):
        if desktop.HAS_INSTALLER:  # its uninstaller asks
            return self.uninstall(False)
        self.turn += 1
        for w in self.body.winfo_children():
            w.destroy()
        page = self.body
        self.title(page, "Uninstall Noor?", "It stops changing your wallpaper and goes away. Today's wallpaper stays until you choose another.")
        for text, cmd in (("Uninstall, but keep my photos and settings", lambda: self.uninstall(False)),
                          ("Uninstall and delete my photos and settings too", lambda: self.uninstall(True)),
                          ("Cancel", self.again)):
            self.button(page, text, cmd, 420, 48, left=True).pack(anchor="w", pady=(0, self.px(10)))

    def uninstall(self, everything):
        try:
            engine.uninstall(everything)
        except OSError as e:
            self.again()
            return self.say(f"Couldn't uninstall from here: {e}", ok=False, stay=True)
        self.root.destroy()

    # ── actions ──
    def say(self, msg, ok=True, stay=False):
        if self.hide:
            self.root.after_cancel(self.hide)
            self.hide = None
        self.status.configure(text=msg, fg=GOLD if ok else RED)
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

    def photo_menu(self, event, p, own):
        look = dict(tearoff=0, bg=CARD, fg=TEXT, activebackground=GOLD, activeforeground=NIGHT, bd=0, relief="flat",
                    selectcolor=GOLD, font=self.font(13))
        menu, moods = tk.Menu(self.root, **look), tk.Menu(self.root, **look)
        now = tk.StringVar(value=engine.mood_of(p) or "")
        for key, name in (("", "Any day and mood"), *LABELS.items()):
            moods.add_radiobutton(label=name, variable=now, value=key, command=lambda k=key: self.keep_for(p, k or None))
        menu.add_command(label="Use it now", command=lambda: self.use_photo(p))
        liked = p in engine.favourites(self.cfg)
        menu.add_command(label="Take out of favourites" if liked else "Add to favourites", command=lambda: (self.like(p), self.again()))
        if own:
            menu.add_cascade(label="Show it for", menu=moods)
            menu.add_command(label="Remove", command=lambda: self.remove_photo(p))
        elif (about := engine.catalog().get(p.stem)) and about.get("title"):  # Noor's own have none
            menu.add_separator()
            page = "https://commons.wikimedia.org/wiki/File:" + quote(about["title"])
            by = about["by"]
            menu.add_command(label="Where it is from" if by == "Unknown" else f"Photo by {by}", command=lambda: webbrowser.open(page))
        menu.tk_popup(event.x_root, event.y_root)

    def use_photo(self, p):
        st = engine.load_state(self.cfg)
        engine.use_photo(self.cfg, st, p, dt.date.today())
        engine.save_state(st)
        self.redraw("Setting your photo…")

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
        self.again()
        self.say(f"It will come up when you pick {LABELS[mood]}" if mood else "It can come up on any day")

    def remove_photo(self, p):
        try:
            copy = engine.remove_photo(self.cfg, p)
        except OSError as e:
            return self.say(f"Couldn't remove it: {e.strerror}", ok=False)
        if self.cfg["photos"] == "mine" and not engine.my_photos(self.cfg):
            engine.change_config(photos="both")
        self.again()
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

    def ask_city(self, **then):
        """In place of the Widget page: a name to search for, then the places with that name."""
        import weather
        self.turn += 1
        turn = self.turn
        for w in self.body.winfo_children():
            w.destroy()
        page = self.body
        self.title(page, "Which city?", "Its name is sent to Open-Meteo.com to find it. This computer's own location is never read.")
        row = tk.Frame(page, bg=NIGHT)
        row.pack(anchor="w")
        box = tk.Label(row, image=self.shape(self.px(440), self.px(44), CARD, LINE), bg=NIGHT, bd=0)
        box.pack(side="left")
        name = tk.Entry(box, bg=CARD, fg=TEXT, insertbackground=GOLD, relief="flat", bd=0, highlightthickness=0, font=self.font(16))
        name.place(x=self.px(16), rely=0.5, anchor="w", width=self.px(408))
        found = tk.Frame(page, bg=NIGHT)

        def choose(c):
            self.weather_asked = None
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

        def search(_=None):
            text = name.get()
            if text.strip():
                self.say(f"Looking for {text.strip()}…", stay=True)
                self.work(lambda: weather.search(text), done)
        self.button(row, "Search", search, 110, 44, on=True).pack(side="left", padx=(self.px(10), 0))
        self.button(row, "Cancel", self.again, 100, 44, fg=MUTED).pack(side="left", padx=(self.px(10), 0))
        found.pack(anchor="w", pady=(self.px(18), 0))
        name.bind("<Return>", search)
        name.focus_set()


def main():
    engine.start_in_background()
    App().root.mainloop()


if __name__ == "__main__":
    main()
