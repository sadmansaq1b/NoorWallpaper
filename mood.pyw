"""Noor Wallpaper: mood picker. Pick a mood (or shuffle), the wallpaper re-renders at once, window closes."""
from __future__ import annotations

import ctypes
import datetime as dt
import os
import queue
import threading
import tkinter as tk
import webbrowser
from pathlib import Path

import engine

ROOT = Path(__file__).resolve().parent

BG = "#0a1730"
CARD = "#12233f"
CARD_HOVER = "#1a3054"
GOLD = "#d8b670"
TEXT = "#f4f0e6"
MUTED = "#8f96a3"

LABELS = {
    "anxious": "Anxious", "sad": "Sad", "angry": "Angry", "lonely": "Lonely",
    "unmotivated": "Unmotivated", "overwhelmed": "Overwhelmed",
    "rizq": "Worried about rizq", "grateful": "Grateful", "hopeful": "Hopeful", "driven": "Driven",
}


def _load_private_fonts():
    """Make the bundled fonts visible to Tk for this process only (no install)."""
    for f in ("CormorantGaramond-Medium.ttf", "CormorantGaramond-MediumItalic.ttf",
              "Inter-Regular.ttf", "Inter-SemiBold.ttf"):
        try:
            ctypes.windll.gdi32.AddFontResourceExW(str(ROOT / "fonts" / f), 0x10, 0)  # FR_PRIVATE
        except Exception:
            pass


class MoodApp:
    def __init__(self):
        engine._dpi_aware()
        _load_private_fonts()
        self.root = root = tk.Tk()
        root.withdraw()
        self.k = k = max(1.0, root.winfo_fpixels("1i") / 96)  # DPI scale
        root.title("Noor · Set Mood")
        root.configure(bg=BG)
        try:
            root.iconbitmap(default=str(ROOT / "packaging" / "noor.ico"))
        except tk.TclError:
            pass
        root.resizable(False, False)
        W, H = int(420 * k), int(566 * k)
        x = (root.winfo_screenwidth() - W) // 2
        y = (root.winfo_screenheight() - H) // 2
        root.geometry(f"{W}x{H}+{x}+{y}")
        root.bind("<Escape>", lambda e: root.destroy())
        from tkinter import font as tkfont
        fams = tkfont.families(root)
        self.serif = next((f for f in fams if f.startswith("Cormorant Garamond")), "Georgia")
        self.sans = "Inter" if "Inter" in fams else "Segoe UI"
        self.sans_bold = "Inter SemiBold" if "Inter SemiBold" in fams else self.sans

        self.cfg = engine.load_config()
        self.state = engine.load_state(self.cfg)
        self.busy = False
        self.buttons = []
        self.q: queue.Queue = queue.Queue()
        self._build()
        root.deiconify()
        root.update_idletasks()
        self._dark_titlebar()
        root.lift()
        root.attributes("-topmost", True)
        root.after(300, lambda: root.attributes("-topmost", False))
        root.focus_force()

    def _dark_titlebar(self):
        try:  # Windows 10 20H1+ uses attribute 20, 1809-1909 used 19
            hwnd = int(self.root.wm_frame(), 16)
            val = ctypes.c_int(1)
            for attr in (20, 19):
                if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val), ctypes.sizeof(val)) == 0:
                    break
            # nudge the non-client area to repaint with the new colour
            ctypes.windll.user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0027)  # NOMOVE|NOSIZE|NOZORDER|FRAMECHANGED
        except Exception:
            pass

    # fonts in points; Tk scales them by DPI itself
    def f(self, family, size, weight="normal", slant="roman"):
        return (family, size, weight, slant) if slant != "roman" else (family, size, weight)

    def _build(self):
        r, k = self.root, self.k
        pad = int(26 * k)
        wrap = tk.Frame(r, bg=BG)
        wrap.pack(fill="both", expand=True, padx=pad, pady=(int(22 * k), int(14 * k)))

        try:
            import wallpaper_core as core
            hy, hm, hd = core.to_hijri(dt.date.today(), int(self.cfg["hijri_offset"]))
            date_line = f"{dt.date.today():%A}  ·  {hd} {core.HIJRI_MONTHS[hm - 1]} {hy}"
        except Exception:
            date_line = f"{dt.date.today():%A, %d %B %Y}"

        tk.Label(wrap, text="N O O R", bg=BG, fg=GOLD, font=self.f(self.sans_bold, 9)).pack()
        tk.Label(wrap, text="How is your heart today?", bg=BG, fg=TEXT,
                 font=self.f(self.serif, 21)).pack(pady=(int(4 * k), 0))
        tk.Label(wrap, text=date_line, bg=BG, fg=MUTED, font=self.f(self.sans, 9)).pack(pady=(int(2 * k), int(16 * k)))

        grid = tk.Frame(wrap, bg=BG)
        grid.pack(fill="x")
        grid.columnconfigure(0, weight=1, uniform="c")
        grid.columnconfigure(1, weight=1, uniform="c")
        moods = list(LABELS)
        for i, m in enumerate(moods):
            b = self._button(grid, LABELS[m], lambda m=m: self.pick(m), selected=self.state["mood"] == m)
            b.grid(row=i // 2, column=i % 2, sticky="ew", padx=int(4 * k), pady=int(4 * k))
        none = self._button(grid, "No mood", lambda: self.pick(None), selected=self.state["mood"] is None,
                            fg=MUTED)
        none.grid(row=len(moods) // 2, column=0, columnspan=2, sticky="ew", padx=int(4 * k), pady=int(4 * k))

        tk.Frame(wrap, bg="#24375a", height=1).pack(fill="x", pady=(int(12 * k), int(12 * k)), padx=int(40 * k))
        sh = self._button(wrap, "↻  Shuffle today's picks", self.shuffle, fg=GOLD, outline=GOLD)
        sh.pack(fill="x", padx=int(4 * k))

        row = tk.Frame(wrap, bg=BG)
        row.pack(fill="x", pady=(int(8 * k), 0))
        for i, (text, cmd) in enumerate((("New photo", self.new_photo), ("Copy text", self.copy_text),
                                         ("Save image", self.save_image), ("Read more", self.read_more))):
            row.columnconfigure(i, weight=1, uniform="a")
            self._button(row, text, cmd, fg=MUTED, size=9, pad=6).grid(row=0, column=i, sticky="ew", padx=int(4 * k))

        self.status = tk.Label(wrap, text="", bg=BG, fg=MUTED, font=self.f(self.sans, 9))
        self.status.pack(side="bottom", pady=(int(8 * k), 0))

    def _button(self, parent, text, cmd, selected=False, fg=TEXT, outline=None, size=10, pad=9):
        k = self.k
        border = GOLD if selected else (outline or "#1f3355")
        outer = tk.Frame(parent, bg=border, padx=1, pady=1)
        lbl = tk.Label(outer, text=text, bg=CARD, fg=GOLD if selected else fg, cursor="hand2",
                       font=self.f(self.sans_bold if selected else self.sans, size), pady=int(pad * k))
        lbl.pack(fill="both", expand=True)

        def enter(_):
            if not self.busy:
                lbl.configure(bg=CARD_HOVER)

        def leave(_):
            lbl.configure(bg=CARD)

        def click(_):
            if not self.busy:
                cmd()
        for w in (outer, lbl):
            w.bind("<Enter>", enter)
            w.bind("<Leave>", leave)
            w.bind("<Button-1>", click)
        self.buttons.append(lbl)
        return outer

    # ── actions ──
    def pick(self, mood):
        self.state["mood"] = mood
        self.state["mood_date"] = dt.date.today().isoformat()
        self._run(f"Setting wallpaper for “{LABELS.get(mood, 'no mood')}”…")

    def shuffle(self):
        self.state["shuffle"] = int(self.state.get("shuffle", 0)) + 1
        self.state["mood_date"] = dt.date.today().isoformat()
        self._run("Shuffling today's picks…")

    def new_photo(self):
        self.state["photo"] = int(self.state.get("photo", 0)) + 1
        self.state["mood_date"] = dt.date.today().isoformat()
        self._run("Choosing another photo…")

    def _say(self, msg, ok=True):
        self.status.configure(text=msg, fg=GOLD if ok else "#e08a8a")

    def _picks(self):
        picks = engine.current_picks(engine.load_state(self.cfg))
        if not picks:
            self._say("Pick a mood or shuffle first", ok=False)
        return picks

    def copy_text(self):
        if picks := self._picks():
            self.root.clipboard_clear()
            self.root.clipboard_append(engine.picks_text(*picks))
            self.root.update()
            self._say("Copied the ayah and hadith")

    def save_image(self):
        try:
            out = engine.save_copy()
            self._say(f"Saved to saved\\{out.name}")
            if engine.FROZEN:  # the folder is out of sight in the installed app, so show it
                os.startfile(out.parent)
        except OSError as e:
            self._say(f"Couldn't save: {e.strerror}", ok=False)

    def read_more(self):
        if picks := self._picks():
            for url in engine.source_urls(*picks):
                webbrowser.open(url)

    def _run(self, msg):
        self.busy = True
        for b in self.buttons:
            b.configure(cursor="watch")
        self.status.configure(text=msg, fg=GOLD)
        engine.save_state(self.state)

        def work():
            try:
                engine.apply(force=True)
                self.q.put(None)
            except Exception as e:  # keep the window open and show what went wrong
                engine.log.exception("mood render failed")
                self.q.put(e)
        threading.Thread(target=work, daemon=True).start()
        self.root.after(100, self._poll)

    def _poll(self):
        try:
            err = self.q.get_nowait()
        except queue.Empty:
            self.root.after(100, self._poll)
            return
        if err is None:
            self.root.destroy()
        else:
            self.busy = False
            for b in self.buttons:
                b.configure(cursor="hand2")
            self.status.configure(text=f"Couldn't set wallpaper: {err}", fg="#e08a8a")


def main():
    MoodApp().root.mainloop()


if __name__ == "__main__":
    main()
