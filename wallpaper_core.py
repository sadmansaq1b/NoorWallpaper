"""Noor al-Qalb: core (platform-independent).

render_wallpaper(day, mood, size, ...) -> PIL.Image
Windows glue (set wallpaper, startup, mood picker, daemon) lives elsewhere.
"""
from __future__ import annotations

import colorsys
import datetime as dt
import functools
import json
import math
import random
import re
import unicodedata
from dataclasses import dataclass, field, replace
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent
FONTS = ROOT / "fonts"

# ── Hijri + occasions ────────────────────────────────────────────────
HIJRI_MONTHS = ["Muharram", "Safar", "Rabi' al-Awwal", "Rabi' al-Akhir", "Jumada al-Ula",
                "Jumada al-Akhirah", "Rajab", "Sha'ban", "Ramadan", "Shawwal",
                "Dhul Qa'dah", "Dhul Hijjah"]

# priority order: first match becomes the "occasion" for the ayah
OCCASION_LABELS = {
    "eid_fitr": "Eid al-Fitr · Eid Mubarak",
    "eid_adha": "Eid al-Adha · Eid Mubarak",
    "arafah": "Day of Arafah",
    "last_ten": "The last ten nights",
    "ramadan": "Ramadan",
    "dhul_hijjah_10": "The ten days of Dhul Hijjah",
    "ashura": "Ashura",
    "friday": "Jumu'ah · read Surah al-Kahf",
    "ayyam_bid": "Ayyam al-Bid · the white days",
    "mon_thu": "A sunnah fasting day",
    "shawwal": "Shawwal · the six fasts",
    "muharram": "Muharram · the month of Allah",
    "rajab": "Rajab · a sacred month",
    "shaban": "Sha'ban",
    "sacred_month": "A sacred month",
}


def to_hijri(day: dt.date, offset_days: int = 0):
    """Umm al-Qura via hijridate, shifted by offset (BD sighting is usually -1)."""
    from hijridate import Gregorian
    h = Gregorian.fromdate(day + dt.timedelta(days=offset_days)).to_hijri()
    return h.year, h.month, h.day


def occasions_for(day: dt.date, hijri) -> list[str]:
    _, m, d = hijri
    wd = day.weekday()  # Mon=0 … Fri=4
    occ = set()
    if m == 10 and d <= 3: occ.add("eid_fitr")
    if m == 12 and 10 <= d <= 13: occ.add("eid_adha")
    if m == 12 and d == 9: occ.add("arafah")
    if m == 9: occ.add("ramadan")
    if m == 9 and d >= 21: occ.add("last_ten")
    if m == 12 and d <= 8: occ.add("dhul_hijjah_10")
    if m == 1 and d in (9, 10): occ.add("ashura")
    if wd == 4: occ.add("friday")
    eid = bool(occ & {"eid_fitr", "eid_adha"})
    # no white-days label on 13 Dhul Hijjah (a day of Tashriq, fasting not allowed)
    if 13 <= d <= 15 and m != 9 and not (m == 12 and d == 13): occ.add("ayyam_bid")
    if wd in (0, 3) and m != 9 and not eid: occ.add("mon_thu")
    if m == 10 and d > 3: occ.add("shawwal")
    if m == 1: occ.add("muharram")
    if m == 7: occ.add("rajab")
    if m == 8: occ.add("shaban")
    if m in (11, 12, 1, 7): occ.add("sacred_month")
    return [k for k in OCCASION_LABELS if k in occ]


# ── content selection ────────────────────────────────────────────────
def load_content(path: Path = ROOT / "content.json", library: Path = ROOT / "library.json", language="en"):
    """The hand-written content.json plus the large library.json (if it is there). In Bangla ("bn"),
    only what has a published Bangla translation that needs no editing."""
    content = json.loads(path.read_text(encoding="utf-8"))
    if library.exists():
        lib = json.loads(library.read_text(encoding="utf-8"))
        content = {k: content[k] + lib[k] for k in ("ayat", "hadith")}
    return in_bangla(content) if language == "bn" else content


@functools.cache
def bangla_words() -> dict:
    """Days, months, occasions, surahs and books in Bangla: our own words, see words_bn.json."""
    return json.loads((ROOT / "words_bn.json").read_text(encoding="utf-8"))


def bangla_digits(s) -> str:
    return str(s).translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))


def in_bangla(content):
    bn, w = json.loads((ROOT / "bangla.json").read_text(encoding="utf-8")), bangla_words()
    ayat, hadith = [], []
    for x in content["ayat"]:
        if meaning := bn["ayat"].get(x["id"]):
            s, numbers = re.search(r"(\d+):([\d–]+)", x["ref"]).groups()
            ayat.append({**x, "meaning": meaning, "ref": f"{w['surah']} {w['surahs'][int(s) - 1]} {bangla_digits(s + ':' + numbers)}",
                         "by": "Rowwad Translation Center", "page": x["ref"], "language": "bn"})
    for x in content["hadith"]:
        if new := bn["hadith"].get(x["id"]):
            books, number = x["ref"].split("  ·  ")
            hadith.append({**x, **new, "ref": "; ".join(w["books"][b] for b in books.split("; ")) + "  ·  " + number,
                           "page": x["ref"], "language": "bn"})
    return {"ayat": ayat, "hadith": hadith}


MOODS = ["anxious", "sad", "angry", "lonely", "unmotivated", "overwhelmed",
         "rizq", "grateful", "hopeful", "driven"]


def length(x) -> float:
    """How long a text is to read: up to 1 looks good in large letters. As in the Android app's Picks.kt."""
    def read(s):
        if x.get("language") == "bn":  # vowel signs take little or no room of their own
            return sum(unicodedata.category(c) not in ("Mn", "Mc") for c in s) / 90
        return len(s) / 110
    if "arabic" not in x:
        return read(x["text"])
    letters = sum(unicodedata.category(c) != "Mn" for c in x["arabic"])
    return max(letters / 80, read(x["meaning"]))


def short_texts(content):
    """Only the short texts, whole as they are. A mood with few of them also gets its next shortest."""
    out = {}
    for kind in ("ayat", "hadith"):
        size = {x["id"]: length(x) for x in content[kind]}
        keep = {i for i, n in size.items() if n <= 1}
        for m in MOODS:
            mine = sorted((x["id"] for x in content[kind] if m in x["tags"]), key=size.get)
            keep |= {i for i in mine[:12] if size[i] <= 1.5}
        out[kind] = [x for x in content[kind] if x["id"] in keep]
    return out


def _pick(pool, seed, seen=()):
    """Seeded choice that prefers items not in `seen` (ids, oldest first). Once the
    whole pool has been seen, it picks from the half shown longest ago."""
    fresh = [x for x in pool if x["id"] not in set(seen)]
    if not fresh:
        last = {i: n for n, i in enumerate(seen)}
        fresh = sorted(pool, key=lambda x: last[x["id"]])[:max(1, len(pool) // 2)]
    return random.Random(seed).choice(fresh)


def _pool(items, tag, resting=()):
    return [x for x in items if tag in x["tags"] and x["id"] not in resting]


@dataclass
class Selection:
    ayah: dict
    hadith: dict
    occasions: list = field(default_factory=list)
    mood: str | None = None
    ayah_reason: str = "general"
    hadith_reason: str = "general"
    label: str | None = None  # occasion or mood line under the date
    what: str = "both"  # what to show of the two: "ayah", "hadith" or "both"
    language: str = "en"
    hadith_arabic: bool = True  # above a hadith that is alone, where there is room for it
    hadith_grade: bool = False  # how authentic it is, below its reference
    font: str = "modern"  # of the English: "elegant", "classic" or "modern"
    box: list | None = None  # where the text is, in parts of the screen: left, top, right, bottom

    @property
    def shown(self) -> list[dict]:
        return {"ayah": [self.ayah], "hadith": [self.hadith]}.get(self.what, [self.ayah, self.hadith])


def _mood_line(mood):
    return "for when you worry about rizq" if mood == "rizq" else f"for when you feel {mood}"


def select(content, day: dt.date, hijri, mood: str | None, shuffle: int = 0,
           seen=(), language="en", mood2: str | None = None) -> Selection:
    """mood2 is a second feeling: the hadith then answers that one, and the ayah the first."""
    occ = occasions_for(day, hijri)
    # weak occasions (whole-month labels) never override a mood
    strong = [o for o in occ if o not in ("sacred_month", "muharram", "rajab", "shaban", "shawwal", "mon_thu")]
    base = f"{day.isoformat()}|{shuffle}"
    # Some occasions have only a few texts (one ayah for every Monday and Thursday), so
    # those rest for about a month once shown and the next tag takes over.
    resting = set(seen[-60:])  # 30 days x ayah + hadith

    # ayah: strong occasion > mood > weak occasion > general
    ayah_tags = strong + ([mood] if mood else []) + [o for o in occ if o not in strong] + ["general"]
    ayah_reason, ayah = "general", None
    for t in ayah_tags:
        p = _pool(content["ayat"], t, resting if t in occ else ())
        if p:
            ayah, ayah_reason = _pick(p, f"{base}|a|{t}", seen), t
            break

    # hadith: mood > another strong occasion > the ayah's occasion > weak occasion > general
    other_strong = [o for o in strong if o != ayah_reason]
    weak = [o for o in occ if o not in strong and o != ayah_reason]
    hadith_tags = ([m for m in (mood2, mood) if m] + other_strong
                   + ([ayah_reason] if ayah_reason in occ else []) + weak + ["general"])
    hadith_reason, hadith = "general", None
    for t in hadith_tags:
        p = _pool(content["hadith"], t, resting if t in occ else ())
        if p:
            hadith, hadith_reason = _pick(p, f"{base}|h|{t}", seen), t
            break
    shown = strong or ([] if mood else occ)
    label = OCCASION_LABELS[shown[0]] if shown else _mood_line(mood) if mood else None
    if label and language == "bn":
        label = bangla_words()["labels"][shown[0] if shown else mood]
    return Selection(ayah, hadith, occ, mood, ayah_reason, hadith_reason, label, language=language)


# ── fonts & text helpers ─────────────────────────────────────────────
_font_cache: dict = {}


def font(name: str, size: int):
    key = (name, size)
    if key not in _font_cache:  # Latin only; BASIC layout is enough and identical everywhere
        _font_cache[key] = ImageFont.truetype(str(FONTS / name), size, layout_engine=ImageFont.Layout.BASIC)
    return _font_cache[key]


class ArabicFont:
    """HarfBuzz shaping + FreeType rasterising. Works the same on Windows, whether or not Pillow
    was built with raqm. Amiri Quran requires real shaping, and so does Bangla."""

    def __init__(self, name: str, size: int):
        import freetype
        import uharfbuzz as hb
        self.size = size
        data = (FONTS / name).read_bytes()
        face = hb.Face(data)
        self.hbfont = hb.Font(face)
        self.upem = face.upem
        self.scale = size / self.upem
        self.ft = freetype.Face(str(FONTS / name))
        self.ft.set_char_size(size * 64)
        self.ascent = self.ft.size.ascender / 64

    # The KFGQPC Uthmani text encodes open dammatan as U+065E; Amiri Quran has it
    # at the standard codepoint U+08F1. Display-only mapping; content.json is untouched.
    _DISPLAY_MAP = str.maketrans({"ٞ": "ࣱ"})

    def shape(self, text):
        import uharfbuzz as hb
        buf = hb.Buffer()
        buf.add_str(text.translate(self._DISPLAY_MAP))
        buf.guess_segment_properties()
        hb.shape(self.hbfont, buf, {})
        return list(zip(buf.glyph_infos, buf.glyph_positions))

    def width(self, text):
        return sum(p.x_advance for _, p in self.shape(text)) * self.scale

    def draw(self, layer: Image.Image, x: float, y: float, text: str, fill):
        import freetype
        base = y + self.ascent
        pen = x
        for info, pos in self.shape(text):
            self.ft.load_glyph(info.codepoint, freetype.FT_LOAD_DEFAULT | freetype.FT_LOAD_NO_HINTING)
            g = self.ft.glyph
            g.render(freetype.FT_RENDER_MODE_NORMAL)
            bm = g.bitmap
            if bm.width and bm.rows:
                mask = Image.frombytes("L", (bm.width, bm.rows), bytes(bm.buffer), "raw", "L", bm.pitch)
                gx = round(pen + pos.x_offset * self.scale + g.bitmap_left)
                gy = round(base - pos.y_offset * self.scale - g.bitmap_top)
                layer.paste(fill, (gx, gy), mask)
            pen += pos.x_advance * self.scale


_ar_cache: dict = {}


def arfont(name: str, size: int) -> ArabicFont:
    if (name, size) not in _ar_cache:
        _ar_cache[(name, size)] = ArabicFont(name, size)
    return _ar_cache[(name, size)]


def _unmarked(s):
    """ā -> a, ḥ -> h. Used for measuring: the marks have no width of their own."""
    if s.isascii():
        return s
    return "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))


def draw_latin(draw, layer, xy, s, f, fill):
    """The Latin fonts have no ready-made ā ī ū ḥ, only separate marks. HarfBuzz puts the
    marks in place, so lines with such letters go through it; the rest use Pillow."""
    if _unmarked(s) == s:
        thin = "Cormorant" in str(f.path)  # its hairlines get lost on a photo
        draw.text(xy, s, font=f, fill=fill, stroke_width=f.size / 90 if thin else 0, stroke_fill=fill)
    else:
        arfont(Path(f.path).name, f.size).draw(layer, *xy, s, fill)


def text_w(draw, s, f, tracking=0):
    if isinstance(f, ArabicFont):
        return f.width(s)
    return draw.textlength(_unmarked(s), font=f) + tracking * max(len(s) - 1, 0)


def wrap(draw, text, f, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if text_w(draw, test, f) <= max_w or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def wrap_even(draw, text, f, max_w):
    """As wrap, with lines of about the same length instead of one word left over."""
    lines = wrap(draw, text, f, max_w)
    lo, hi = max_w / 2, max_w
    while len(lines) > 1 and hi - lo > max_w / 50:
        mid = (lo + hi) / 2
        tried = wrap(draw, text, f, mid)
        if len(tried) == len(lines) and all(text_w(draw, ln, f) <= mid for ln in tried):
            lines, hi = tried, mid
        else:
            lo = mid
    return lines


def quoted(meaning):
    """In quotation marks, unless the translation has its own."""
    return meaning if "“" in meaning else f"“{meaning}”"


def draw_tracked(draw, xy, s, f, fill, tracking):
    x, y = xy
    for ch in s:
        draw.text((x, y), ch, font=f, fill=fill)
        x += draw.textlength(ch, font=f) + tracking


# ── backgrounds ──────────────────────────────────────────────────────
PALETTES = [  # (top-left, bottom-right, pattern line, accent)
    ((12, 28, 58), (3, 8, 20), (120, 160, 220), (216, 182, 112)),   # midnight navy + gold
    ((6, 40, 34), (2, 13, 12), (110, 190, 160), (218, 188, 122)),   # deep emerald
    ((46, 14, 22), (14, 4, 8), (210, 120, 130), (224, 188, 132)),   # dark maroon
    ((8, 34, 44), (2, 10, 15), (110, 200, 210), (206, 194, 150)),   # teal night
    ((28, 22, 50), (8, 6, 16), (170, 150, 225), (222, 192, 142)),   # indigo
]


def _gradient(size, c1, c2):
    W, H = size
    small = Image.new("RGB", (64, 64))
    px = small.load()
    for y in range(64):
        for x in range(64):
            t = (x / 63 * 0.45 + y / 63 * 0.55)
            px[x, y] = tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))
    return small.resize(size, Image.BICUBIC)


def _star_pattern(size, color, cell, alpha):
    """Faint 8-fold star lattice (two rotated squares per cell + links)."""
    W, H = size
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    col = color + (alpha,)
    r = cell * 0.36
    lw = max(1, cell // 90)
    for gy in range(-2, 2 * H // cell + 3):
        for gx in range(-1, W // cell + 2):
            cx, cy = gx * cell + (cell / 2 if gy % 2 else 0), gy * cell * 0.5
            for rot in (0, 45):
                pts = [(cx + r * math.cos(math.radians(rot + 45 + 90 * k)),
                        cy + r * math.sin(math.radians(rot + 45 + 90 * k))) for k in range(4)]
                d.line(pts + [pts[0]], fill=col, width=lw)
            d.ellipse([cx - r * 0.18, cy - r * 0.18, cx + r * 0.18, cy + r * 0.18], outline=col, width=lw)
    return layer


def generated_background(size, seed):
    rng = random.Random(seed)
    c1, c2, line, accent = rng.choice(PALETTES)
    W, H = size
    img = _gradient(size, c1, c2).convert("RGBA")
    img.alpha_composite(_star_pattern(size, line, cell=int(H / 5.5), alpha=16))
    # soft glow behind the text column
    glow = Image.new("RGBA", size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gx, gy, gr = int(W * 0.70), int(H * 0.48), int(H * 0.55)
    gd.ellipse([gx - gr, gy - gr, gx + gr, gy + gr], fill=accent + (34,))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(H // 6)))
    return img.convert("RGB"), accent


# How a photo is softened for a mood: the photo should answer the feeling, not mirror it.
#   glow      0-1, how much of a blurred copy is mixed in (takes the hard edges off)
#   contrast  below 1 is gentler
#   colour    above 1 is richer
#   tint      a colour the light leans towards, and how far (0-1)
# Nothing here darkens the photo: the text takes its colour from it instead (see Tones).
FINISH = {
    "anxious":     dict(glow=0.55, contrast=0.88, colour=1.30, tint=((255, 226, 208), 0.10)),   # held, warm, quiet
    "sad":         dict(glow=0.45, contrast=0.92, colour=1.20, tint=((255, 220, 182), 0.13)),  # warm light
    "lonely":      dict(glow=0.35, contrast=0.94, colour=1.20, tint=((255, 212, 168), 0.10)),   # a lamp left on
    "overwhelmed": dict(glow=0.55, contrast=0.86, colour=1.20, tint=((248, 236, 226), 0.08)),  # empty and still
    "angry":       dict(glow=0.30, contrast=0.90, colour=1.10, tint=((200, 228, 230), 0.12)),  # cool water
    "grateful":    dict(glow=0.22, contrast=0.96, colour=1.05, tint=((255, 226, 190), 0.06)),
    "hopeful":     dict(glow=0.22, contrast=0.98, colour=1.05, tint=((255, 220, 176), 0.06)),
}
PLAIN = dict(glow=0, contrast=1, colour=1, tint=None)


# The same photo at another time of day, for "Light follows the day". By day it stays as it is.
LIGHT = {
    "dawn": dict(contrast=0.97, colour=0.95, tint=((186, 202, 238), 0.10)),
    "dusk": dict(contrast=1.0, colour=1.08, tint=((255, 196, 142), 0.12)),
    "night": dict(contrast=0.95, colour=0.85, tint=((146, 168, 222), 0.14), shade=40),
}


def soften(im: Image.Image, glow, contrast, colour, tint) -> Image.Image:
    W, H = im.size
    if glow:
        small = im.resize((W // 8, H // 8), Image.BOX).filter(ImageFilter.GaussianBlur(H / 8 / 60))
        im = Image.blend(im, small.resize((W, H), Image.BICUBIC), glow)
    if contrast != 1:
        im = ImageEnhance.Contrast(im).enhance(contrast)
    if colour != 1:
        im = ImageEnhance.Color(im).enhance(colour)
    if tint:
        hue, amount = tint
        im = Image.blend(im, ImageChops.multiply(im, Image.new("RGB", im.size, hue)), min(1, amount * 4))
        im = Image.blend(im, Image.new("RGB", im.size, hue), amount * 0.35)
    return im


# ── the colour of the text ───────────────────────────────────────────
@dataclass(frozen=True)
class Ink:
    """The colours of the text: light or dark, in shades that go with the photo."""
    dark: bool
    white: tuple
    soft: tuple
    muted: tuple
    accent: tuple


LINEAR = [v / 255 / 12.92 if v <= 10 else ((v / 255 + 0.055) / 1.055) ** 2.4 for v in range(256)]


def luminance(rgb) -> float:
    return 0.2126 * LINEAR[rgb[0]] + 0.7152 * LINEAR[rgb[1]] + 0.0722 * LINEAR[rgb[2]]


def contrast(a: float, b: float) -> float:
    """Between two luminances, from 1 to 21, as WCAG counts it."""
    return (max(a, b) + 0.05) / (min(a, b) + 0.05)


def _hls(hue, light, colour) -> tuple:
    return tuple(round(v * 255) for v in colorsys.hls_to_rgb(hue % 1, light, colour))


class Tones:
    """Picks the text colours for a photo: cream or a deep shade of the photo's own colour, whichever stands
    out more, and an accent that differs from it. The photo itself is left as it is."""

    def __init__(self, im: Image.Image, text_side="right", accent=None):
        W, H = self.size = im.size
        centre = CENTRES.get(text_side, 0.70)
        self.x = int(W * (centre - 0.18)), int(W * (centre + 0.18))
        self.im = im.crop((self.x[0], 0, self.x[1], H)).resize((48, 90), Image.BOX)
        r, g, b = self.im.resize((1, 1), Image.BOX).getpixel((0, 0))
        hue, _, colour = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
        warm = hue < 0.19 or hue > 0.88
        grey = colour < 0.10
        deep = 0.62 if hue < 0.75 else (0.9 if warm else hue)  # what is used where the photo has no colour of its own
        own = min(0.75, 0.35 + colour) if not grey else 0.35
        hue = deep if grey else hue
        self.light = Ink(False, (255, 253, 247), (255, 251, 242), (247, 241, 228),
                         accent or ((255, 233, 190) if grey or not warm else (255, 240, 208)))
        self.dark = Ink(True, _hls(hue, 0.075, own), _hls(hue, 0.10, own), _hls(hue, 0.12, own),
                        _hls(0.02 if grey or not warm else 0.94, 0.17, 0.75))
        self.fixed = accent is not None
        self.main = self.light if self.fixed else self._better(0.08, 0.92)[0]
        self.bands = []  # (top, bottom, dark, how much of a halo the letters need there)

    def _levels(self, top, bottom):
        top = max(0, min(88, int(top * 90)))
        part = self.im.crop((0, top, 48, max(top + 2, min(90, math.ceil(bottom * 90)))))
        data = part.tobytes()
        levels = sorted(luminance(data[i:i + 3]) for i in range(0, len(data), 3))
        return levels[len(levels) // 10], levels[len(levels) * 9 // 10]

    def _better(self, top, bottom):
        """The ink that stands out more there, and by how much each does against the least kind parts."""
        low, high = self._levels(top, bottom)
        light, dark = contrast(luminance(self.light.white), high), contrast(low, luminance(self.dark.white))
        return (self.dark if dark > light else self.light), light, dark

    def clear(self) -> float:
        """How well a text would stand out here: the contrast of its weakest part, for a usual layout."""
        return min(max(self._better(*part)[1:]) for part in ((0.18, 0.28), (0.29, 0.55), (0.60, 0.82)))

    def at(self, top, bottom) -> Ink:
        """For a block of text between these heights in pixels. It keeps to the ink of the block above it (or else the
        main one) unless the other is clearly better."""
        H = self.size[1]
        better, light, dark = self._better(top / H, bottom / H)
        ink = self.main
        if not self.fixed and better is not ink and max(light, dark) > 1.3 * min(light, dark) and min(light, dark) < (3 if self.bands else 4.5):
            ink = better
        self.main = ink
        reached = dark if ink.dark else light
        self.bands.append((int(top), int(bottom), ink.dark, max(0.0, min(1.0, (6 - reached) / 4))))
        if reached < 4.5:  # no fainter shades where every bit counts
            ink = replace(ink, soft=ink.white, muted=ink.white)
        return ink


def best_side(im: Image.Image) -> str:
    """For "auto": right, or the centre where the text stands out clearly better. Never left, where most have their icons."""
    right, centre = (Tones(im, side).clear() for side in ("right", "centre"))
    return "centre" if right < 4.5 and centre > 1.25 * right else "right"


CENTRES = {"left": 0.30, "centre": 0.50, "right": 0.70}  # of the text column


def photo_background(path: Path, size, finish=PLAIN, light="day") -> Image.Image:
    W, H = size
    im = Image.open(path).convert("RGB")
    s = max(W / im.width, H / im.height)
    im = im.resize((math.ceil(im.width * s), math.ceil(im.height * s)), Image.LANCZOS)
    l, t = (im.width - W) // 2, (im.height - H) // 2
    im = im.crop((l, t, l + W, t + H))
    im = soften(im, finish["glow"], finish["contrast"], finish["colour"], finish["tint"])
    im = im.convert("RGB")
    if now := LIGHT.get(light):
        im = soften(im, 0, now["contrast"], now["colour"], now["tint"])
        im = Image.blend(im, Image.new("RGB", size), now.get("shade", 0) / 255)
    return im


def _box(over: Image.Image) -> list:
    W, H = over.size
    return [round(v / n, 4) for v, n in zip(over.getchannel("A").getbbox() or (0, 0, W, H), (W, H, W, H))]


def halo(img: Image.Image, over: Image.Image, bands):
    """A faint, wide haze around letters that would not stand out enough by their colour alone: never a hard
    shadow, and none at all where the colour is enough."""
    W, H = img.size
    letters = over.getchannel("A").resize((W // 4, H // 4), Image.BOX)
    for dark in (False, True):
        need = Image.new("L", letters.size)
        for top, bottom, is_dark, much in bands:
            if is_dark == dark and much:
                need.paste(int(255 * HALO * much), (0, top // 4, W // 4, bottom // 4))
        if need.getbbox():
            haze = ImageChops.multiply(letters, need).filter(ImageFilter.GaussianBlur(H / 4 / 90))
            haze = haze.point(lambda v: min(int(255 * HALO), int(v * 1.6)))
            img.paste((255, 252, 246) if dark else (10, 16, 28), (0, 0), haze.resize((W, H), Image.BICUBIC))


HALO = 0.38  # the most of it there may be


# ── layout / render ──────────────────────────────────────────────────
def text_fonts(language, style="modern"):
    """name -> font at a size, for the parts of the wallpaper that aren't Arabic. The Bangla letters are
    larger than the Latin ones at the same size."""
    if language == "bn":
        return {"small": lambda n: arfont("TiroBangla-Regular.ttf", round(n * 1.28)),
                "meaning": lambda n: arfont("TiroBangla-Regular.ttf", round(n * 0.82)),
                "hadith": lambda n: arfont("TiroBangla-Regular.ttf", round(n * 0.82))}
    meaning, hadith, grow = {  # the last makes them look equally large
        "classic": ("Marcellus-Regular.ttf", "Marcellus-Regular.ttf", 0.86),
        "elegant": ("CormorantGaramond-MediumItalic.ttf", "CormorantGaramond-Medium.ttf", 1),
    }.get(style, ("Inter-Regular.ttf", "Inter-Regular.ttf", 0.8))
    return {"small": lambda n: font("Inter-Regular.ttf", round(n)),
            "meaning": lambda n: font(meaning, round(n * grow)), "hadith": lambda n: font(hadith, round(n * grow))}


def grade_lines(d, sel, f, width):
    return wrap(d, sel.hadith["grade"], f, width) if sel.hadith_grade and sel.hadith.get("grade") else []


def fit_text(d, sel: Selection, size):
    """Wrap the texts and find the largest scale at which the whole column fits."""
    W, H = size
    col_w, fonts = int(W * 0.36), text_fonts(sel.language, sel.font)
    for scale in (1.0, 0.92, 0.85, 0.78, 0.72, 0.66, 0.6):
        u = H / 1080 * scale
        f_ref = fonts["small"](15 * u)
        f_ar = arfont("AmiriQuran.ttf", round(46 * u))
        f_mean, f_had = fonts["meaning"](31 * u), fonts["hadith"](27 * u)

        ar_lines = wrap(d, sel.ayah["arabic"], f_ar, col_w)
        mean_lines = wrap(d, sel.ayah["meaning"], f_mean, col_w * 0.92)
        had_lines = wrap(d, sel.hadith["text"], f_had, col_w * 0.92)
        grade = grade_lines(d, sel, f_ref, col_w * 0.8)
        more = 0.32 if sel.language == "bn" else 0
        lh_ar, lh_mean, lh_had = 2.1 * f_ar.size, (1.32 + more) * f_mean.size, (1.36 + more) * f_had.size
        gap = 34 * u * (1.2 if sel.language == "bn" else 1)
        total = (len(ar_lines) * lh_ar + gap * 1.0 + len(mean_lines) * lh_mean + gap * 0.4 + f_ref.size
                 + gap * 2.2 + len(had_lines) * lh_had + gap * 0.4 + f_ref.size + len(grade) * f_ref.size * 1.7)
        if total <= H * 0.82:
            break
    # evened out only now, since that never changes how many lines there are
    ar_lines = wrap_even(d, sel.ayah["arabic"], f_ar, col_w)
    mean_lines = wrap_even(d, sel.ayah["meaning"], f_mean, col_w * 0.92)
    had_lines = wrap_even(d, sel.hadith["text"], f_had, col_w * 0.92)
    return u, total, (f_ar, f_mean, f_had, f_ref), (ar_lines, mean_lines, had_lines, grade), (lh_ar, lh_mean, lh_had), gap


def fit_one(d, sel: Selection, size):
    """The same for a single ayah or hadith, which gets much larger letters."""
    W, H = size
    col_w, fonts, ayah = int(W * 0.38), text_fonts(sel.language, sel.font), sel.what == "ayah"
    arabic = sel.ayah["arabic"] if ayah else sel.hadith.get("ar", "") if sel.hadith_arabic else ""
    words = sel.ayah["meaning"] if ayah else sel.hadith["text"]
    for scale in (1.0, 0.92, 0.85, 0.78, 0.72, 0.66, 0.6, 0.54, 0.48):
        k = H / 1080
        u = k * scale
        f_ar = arfont("AmiriQuran.ttf", round(62 * u)) if ayah else arfont("Amiri-Regular.ttf", round(50 * u))
        f_text = fonts["meaning"](34 * u) if ayah else fonts["hadith"]((38 if arabic else 47) * u)
        ar = wrap(d, arabic, f_ar, col_w) if arabic else []
        text = wrap(d, words, f_text, col_w * 0.94)
        grade = [] if ayah else grade_lines(d, sel, fonts["small"](16 * k), col_w * 0.8)
        lh_ar, lh_text = (2.05 if ayah else 1.7) * f_ar.size, (1.62 if sel.language == "bn" else 1.3) * f_text.size
        gap = (46 if ayah else 38) * u * (1.35 if sel.language == "bn" else 1)
        total = (len(ar) * lh_ar + (gap if ar else 0) + len(text) * lh_text + gap * 0.8
                 + 17 * k + len(grade) * 28 * k)
        if total <= H * 0.8:
            break
    ar, text = wrap_even(d, arabic, f_ar, col_w) if arabic else [], wrap_even(d, words, f_text, col_w * 0.94)
    return k, total, f_ar, f_text, ar, text, lh_ar, lh_text, gap, grade


def render_wallpaper(day: dt.date, mood: str | None, size=(1920, 1080), *,
                     content=None, hijri_offset=-1, shuffle=0, background: Path | None = None,
                     text_side="right", seen=(), soft=True, what="both", short=False,
                     language="en", hadith_arabic=True, hadith_grade=False, light="day", mood2=None,
                     text_font="modern") -> tuple[Image.Image, Selection]:
    content = content or load_content(language=language)
    hijri = to_hijri(day, hijri_offset)
    sel = select(short_texts(content) if short else content, day, hijri, mood, shuffle, seen, language, mood2)
    sel.what, sel.hadith_arabic, sel.hadith_grade = what, hadith_arabic, hadith_grade
    sel.font = text_font
    W, H = size

    if background:
        bg = photo_background(background, size, FINISH.get(mood, PLAIN) if soft else PLAIN, light)
        text_side = best_side(bg) if text_side == "auto" else text_side
        tones = Tones(bg, text_side)
    else:
        bg, gold = generated_background(size, seed=day.isoformat())
        tones = Tones(bg, text_side, gold)
    img = bg.convert("RGBA")
    over = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(over)

    col_w = int(W * 0.36)
    cx = int(W * CENTRES.get(text_side, 0.70))

    y = 0.0

    def colours(high):
        """The colours for the next block of text, which is this high."""
        nonlocal WHITE, SOFT, MUTED, accent
        ink = tones.at(y - 8 * H / 1080, y + high)
        WHITE, SOFT, MUTED, accent = ink.white, ink.soft, ink.muted, ink.accent
    WHITE = SOFT = MUTED = accent = (0, 0, 0)

    def centered(s, f, fill, tracking=0.0):
        nonlocal y
        if isinstance(f, ArabicFont):
            f.draw(over, cx - f.width(s) / 2, y, s, fill)
        elif tracking:
            w = text_w(d, s, f, tracking=tracking)
            draw_tracked(d, (cx - w / 2, y), s, f, fill, tracking)
        else:
            draw_latin(d, over, (cx - text_w(d, s, f) / 2, y), s, f, fill)

    def hadith_line(ln, f, f_sym, fill=None):
        """ﷺ isn't in the Latin font: draw it with Amiri."""
        fill = fill or WHITE + (255,)
        if "ﷺ" not in ln:
            return centered(ln, f, fill)
        parts = ln.split("ﷺ")
        widths = [text_w(d, p, f) for p in parts]
        sw = text_w(d, "ﷺ", f_sym)
        x = cx - (sum(widths) + sw * (len(parts) - 1)) / 2
        for i, p in enumerate(parts):
            draw_latin(d, over, (x, y), p, f, fill)
            x += widths[i]
            if i < len(parts) - 1:
                f_sym.draw(over, x, y - f.size * 0.30, "ﷺ", accent + (255,))
                x += sw

    fonts = text_fonts(language, text_font)

    if sel.what != "both":
        k, total, f_ar, f_text, ar_lines, lines, lh_ar, lh_text, gap, grade = fit_one(d, sel, size)
        f_ref = fonts["small"](18 * k)
        y = (H - total) / 2
        if ar_lines:
            colours(len(ar_lines) * lh_ar)
        for ln in ar_lines:
            centered(ln, f_ar, WHITE + (255,))
            y += lh_ar
        if ar_lines:
            y += gap
        colours(len(lines) * lh_text + gap * 0.8 + (30 + len(grade) * 28) * k)
        f_sym = arfont("Amiri-Regular.ttf", f_text.size)
        for ln in lines:
            hadith_line(ln, f_text, f_sym)
            y += lh_text
        y += gap * 0.8
        centered(sel.shown[0]["ref"], f_ref, MUTED + (255,))
        for ln in grade:
            y += 28 * k
            centered(ln, f_ref, accent + (255,))
        sel.box = _box(over)
        halo(img, over, tones.bands)
        img.alpha_composite(over)
        return img.convert("RGB"), sel

    u, total, fonts, lines, heights, gap = fit_text(d, sel, size)
    f_ar, f_mean, f_had, f_ref = fonts
    ar_lines, mean_lines, had_lines, grade = lines
    lh_ar, lh_mean, lh_had = heights
    f_sym = arfont("Amiri-Regular.ttf", round(27 * u))

    # The Arabic, its meaning and where it is from; then the same for the hadith. Nothing else.
    y = (H - total) / 2
    colours(len(ar_lines) * lh_ar + gap + len(mean_lines) * lh_mean + f_ref.size)
    for ln in ar_lines:
        centered(ln, f_ar, WHITE + (255,))
        y += lh_ar
    y += gap * 1.0
    for ln in mean_lines:
        centered(ln, f_mean, SOFT + (255,))
        y += lh_mean
    y += gap * 0.4
    centered(sel.ayah["ref"], f_ref, MUTED + (255,))
    y += f_ref.size + gap * 2.2

    colours(len(had_lines) * lh_had + gap * 0.4 + f_ref.size * (1 + 1.7 * len(grade)))
    for ln in had_lines:
        hadith_line(ln, f_had, f_sym)
        y += lh_had
    y += gap * 0.4
    centered(sel.hadith["ref"], f_ref, MUTED + (255,))
    for ln in grade:
        y += f_ref.size * 1.7
        centered(ln, f_ref, accent + (255,))

    sel.box = _box(over)
    halo(img, over, tones.bands)
    img.alpha_composite(over)
    return img.convert("RGB"), sel


if __name__ == "__main__":
    import sys
    day = dt.date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else dt.date.today()
    mood = sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] != "-" else None
    im, sel = render_wallpaper(day, mood)
    out = ROOT / f"preview_{day}_{mood or 'none'}.png"
    im.save(out)
    print(out, sel.ayah_reason, sel.ayah["ref"], "|", sel.hadith_reason, sel.hadith["ref"])
