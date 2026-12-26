"""Noor al-Qalb: core (platform-independent).

render_wallpaper(day, mood, size, ...) -> PIL.Image
Windows glue (set wallpaper, startup, mood picker, daemon) lives elsewhere.
"""
from __future__ import annotations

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
    font: str = "elegant"  # of the English: "elegant", "classic" or "modern"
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
        draw.text(xy, s, font=f, fill=fill)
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
    return img.convert("RGB"), replace(LIGHT_INK, accent=accent)


# How a photo is softened for a mood: the photo should answer the feeling, not mirror it.
#   glow      0-1, how much of a blurred copy is mixed in (takes the hard edges off)
#   contrast  below 1 is gentler
#   colour    above 1 is richer, so pastels survive the shading
#   tint      a colour the light leans towards, and how far (0-1)
#   shade     darkness (0-255) laid over the whole photo; less feels lighter
FINISH = {
    "anxious":     dict(glow=0.55, contrast=0.88, colour=1.30, tint=((255, 226, 208), 0.10), shade=8),   # held, warm, quiet
    "sad":         dict(glow=0.45, contrast=0.92, colour=1.20, tint=((255, 220, 182), 0.13), shade=10),  # warm light
    "lonely":      dict(glow=0.35, contrast=0.94, colour=1.20, tint=((255, 212, 168), 0.10), shade=8),   # a lamp left on
    "overwhelmed": dict(glow=0.55, contrast=0.86, colour=1.20, tint=((248, 236, 226), 0.08), shade=10),  # empty and still
    "angry":       dict(glow=0.30, contrast=0.90, colour=1.10, tint=((200, 228, 230), 0.12), shade=20),  # cool water
    "grateful":    dict(glow=0.22, contrast=0.96, colour=1.05, tint=((255, 226, 190), 0.06), shade=30),
    "hopeful":     dict(glow=0.22, contrast=0.98, colour=1.05, tint=((255, 220, 176), 0.06), shade=30),
}
PLAIN = dict(glow=0, contrast=1, colour=1, tint=None, shade=25)


# The same photo at another time of day, for "Light follows the day". By day it stays as it is.
LIGHT = {
    "dawn": dict(contrast=0.97, colour=0.95, tint=((186, 202, 238), 0.10), shade=10),
    "dusk": dict(contrast=1.0, colour=1.08, tint=((255, 196, 142), 0.12), shade=8),
    "night": dict(contrast=0.95, colour=0.85, tint=((146, 168, 222), 0.14), shade=60),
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


@dataclass(frozen=True)
class Ink:
    """The colours of the text: light on most photos, dark on bright ones."""
    dark: bool
    white: tuple
    soft: tuple
    muted: tuple
    accent: tuple


LIGHT_INK = Ink(False, (255, 253, 247), (238, 234, 224), (232, 227, 216), (242, 216, 166))
DARK_INK = Ink(True, (28, 24, 22), (48, 42, 38), (54, 47, 42), (74, 46, 12))

# How bright (0-255) the photo is where the text goes decides which ink it gets: the one that
# needs the photo changed the least.
LIGHT_MIN = 168  # dark text: the darkest tenth behind it is lifted to this
SHADE_MAX = 106  # light text: the brightest tenth behind it is brought down to this
MIN_SHADE = 30  # 0-255, the least shade behind light text


def choose_ink(levels) -> tuple[Ink, float]:
    """The ink for a photo, and how much white or black (0-255) goes behind the text.
    levels: how bright the photo is there, as a list of 0-255."""
    levels = sorted(levels)
    low, high = levels[int(len(levels) * 0.1)], levels[int(len(levels) * 0.9)]
    lift = max(0, 255 * (LIGHT_MIN - low) / max(255 - low, 1))
    shade = max(MIN_SHADE, 255 * (1 - SHADE_MAX / max(high, 1)))
    return (DARK_INK, lift) if lift < shade else (LIGHT_INK, shade)


CENTRES = {"left": 0.30, "centre": 0.50, "right": 0.70}  # of the text column


def photo_background(path: Path, size, text_side="right", finish=PLAIN, light="day"):
    W, H = size
    im = Image.open(path).convert("RGB")
    s = max(W / im.width, H / im.height)
    im = im.resize((math.ceil(im.width * s), math.ceil(im.height * s)), Image.LANCZOS)
    l, t = (im.width - W) // 2, (im.height - H) // 2
    im = im.crop((l, t, l + W, t + H))
    im = soften(im, finish["glow"], finish["contrast"], finish["colour"], finish["tint"])
    im = im.convert("RGB")
    im = Image.blend(im, Image.new("RGB", size), finish["shade"] / 255)
    if now := LIGHT.get(light):
        im = soften(im, 0, now["contrast"], now["colour"], now["tint"])
        im = Image.blend(im, Image.new("RGB", size), now["shade"] / 255)

    # One even veil centred on the text column: black behind light text, white behind dark text.
    centre = CENTRES.get(text_side, 0.70)
    col = im.crop((int(W * (centre - 0.2)), int(H * 0.08), int(W * (centre + 0.2)), int(H * 0.92)))
    ink, alpha = choose_ink(col.convert("L").resize((40, 40), Image.BOX).tobytes())
    soft = Image.new("L", (256, 1))
    for x in range(256):
        inward = {"right": centre - x / 255, "left": x / 255 - centre}.get(text_side, abs(x / 255 - centre))
        away = min(1, max(0.0, inward - 0.20) / 0.48)  # full from the screen edge past the text, then fades out
        soft.putpixel((x, 0), int(alpha * (1 - away ** 2 * (3 - 2 * away))))
    im.paste((255, 255, 255) if ink.dark else (0, 0, 0), (0, 0), soft.resize(size, Image.BICUBIC))
    return im, ink


def _box(over: Image.Image) -> list:
    W, H = over.size
    return [round(v / n, 4) for v, n in zip(over.getchannel("A").getbbox() or (0, 0, W, H), (W, H, W, H))]


def text_shadow(img: Image.Image, over: Image.Image, dark=False):
    """A soft shadow right behind light letters, or a soft glow behind dark ones, so the photo itself is changed less."""
    W, H = img.size
    letters = over.getchannel("A").resize((W // 2, H // 2), Image.BOX)
    for radius, strength in ((H / 135, 0.75), (H / 540, 0.45)):
        shadow = letters.filter(ImageFilter.GaussianBlur(radius / 2)).point(lambda v: int(v * strength))
        img.paste((255, 255, 255) if dark else (0, 0, 0), (0, 0), shadow.resize((W, H), Image.BILINEAR))


# ── layout / render ──────────────────────────────────────────────────
def _ornament(draw, cx, cy, w, accent, s):
    draw.line([(cx - w / 2, cy), (cx - s * 1.8, cy)], fill=accent + (110,), width=max(1, s // 6))
    draw.line([(cx + s * 1.8, cy), (cx + w / 2, cy)], fill=accent + (110,), width=max(1, s // 6))
    for rot in (0, 45):
        pts = [(cx + s * math.cos(math.radians(rot + 45 + 90 * k)),
                cy + s * math.sin(math.radians(rot + 45 + 90 * k))) for k in range(4)]
        draw.polygon(pts, outline=accent + (220,))


def text_fonts(language, style="elegant"):
    """name -> font at a size, for the parts of the wallpaper that aren't Arabic. The Bangla letters are
    larger than the Latin ones at the same size."""
    if language == "bn":
        return {"label": lambda n: arfont("TiroBangla-Regular.ttf", round(n * 1.28)),
                "small": lambda n: arfont("TiroBangla-Regular.ttf", round(n * 1.28)),
                "meaning": lambda n: arfont("TiroBangla-Regular.ttf", round(n * 0.82)),
                "hadith": lambda n: arfont("TiroBangla-Regular.ttf", round(n * 0.82))}
    meaning, hadith, grow = {  # the last makes them look equally large
        "classic": ("Marcellus-Regular.ttf", "Marcellus-Regular.ttf", 0.86),
        "modern": ("Inter-Regular.ttf", "Inter-Regular.ttf", 0.76),
    }.get(style, ("CormorantGaramond-MediumItalic.ttf", "CormorantGaramond-Medium.ttf", 1))
    return {"label": lambda n: font("Inter-SemiBold.ttf", round(n)), "small": lambda n: font("Inter-Regular.ttf", round(n)),
            "meaning": lambda n: font(meaning, round(n * grow)), "hadith": lambda n: font(hadith, round(n * grow))}


def grade_lines(d, sel, f, width):
    return wrap(d, sel.hadith["grade"].upper(), f, width) if sel.hadith_grade and sel.hadith.get("grade") else []


def fit_text(d, sel: Selection, size):
    """Wrap the texts and find the largest scale at which the whole column fits."""
    W, H = size
    col_w, fonts = int(W * 0.36), text_fonts(sel.language, sel.font)
    for scale in (1.0, 0.92, 0.85, 0.78, 0.72, 0.66, 0.6):
        u = H / 1080 * scale
        f_lab, f_lab2, f_ref = fonts["label"](15 * u), fonts["small"](15 * u), fonts["small"](13 * u)
        f_ar = arfont("AmiriQuran.ttf", round(46 * u))
        f_mean, f_had = fonts["meaning"](31 * u), fonts["hadith"](27 * u)

        ar_lines = wrap(d, sel.ayah["arabic"], f_ar, col_w)
        mean_lines = wrap(d, quoted(sel.ayah["meaning"]), f_mean, col_w * 0.92)
        had_lines = wrap(d, sel.hadith["text"], f_had, col_w * 0.92)
        grade = grade_lines(d, sel, f_ref, col_w * 0.8)
        more = 0.32 if sel.language == "bn" else 0
        lh_ar, lh_mean, lh_had = 2.1 * f_ar.size, (1.32 + more) * f_mean.size, (1.36 + more) * f_had.size
        gap = 34 * u * (1.2 if sel.language == "bn" else 1)
        total = (f_lab.size * 1.8 + f_lab2.size * 1.6 + gap * 1.4 + len(ar_lines) * lh_ar + gap * 0.9
                 + len(mean_lines) * lh_mean + gap * 0.5 + f_ref.size + gap * 1.6 + 14 * u + gap * 1.1
                 + f_ref.size * 1.8 + len(had_lines) * lh_had + gap * 0.5 + f_ref.size
                 + len(grade) * f_ref.size * 1.7)
        if total <= H * 0.82:
            break
    return u, total, (f_lab, f_lab2, f_ar, f_mean, f_had, f_ref), (ar_lines, mean_lines, had_lines, grade), (lh_ar, lh_mean, lh_had)


def fit_one(d, sel: Selection, size):
    """The same for a single ayah or hadith, which gets much larger letters."""
    W, H = size
    col_w, fonts, ayah = int(W * 0.38), text_fonts(sel.language, sel.font), sel.what == "ayah"
    arabic = sel.ayah["arabic"] if ayah else sel.hadith.get("ar", "") if sel.hadith_arabic else ""
    for scale in (1.0, 0.92, 0.85, 0.78, 0.72, 0.66, 0.6, 0.54, 0.48):
        k = H / 1080
        u = k * scale
        f_ar = arfont("AmiriQuran.ttf", round(74 * u)) if ayah else arfont("Amiri-Regular.ttf", round(50 * u))
        f_text = fonts["meaning"](40 * u) if ayah else fonts["hadith"]((38 if arabic else 47) * u)
        ar = wrap_even(d, arabic, f_ar, col_w) if arabic else []
        text = wrap_even(d, quoted(sel.ayah["meaning"]) if ayah else sel.hadith["text"], f_text, col_w * 0.94)
        grade = [] if ayah else grade_lines(d, sel, fonts["small"](16 * k), col_w * 0.8)
        lh_ar, lh_text = (2.05 if ayah else 1.7) * f_ar.size, (1.62 if sel.language == "bn" else 1.3) * f_text.size
        gap = (46 if ayah else 38) * u * (1.35 if sel.language == "bn" else 1)
        total = (70 * k + (66 if ar else 88) * k + len(ar) * lh_ar + (gap if ar else 0) + len(text) * lh_text + gap * 1.1
                 + 17 * k + len(grade) * 28 * k)
        if total <= H * 0.8:
            break
    return k, total, f_ar, f_text, ar, text, lh_ar, lh_text, gap, grade


def render_wallpaper(day: dt.date, mood: str | None, size=(1920, 1080), *,
                     content=None, hijri_offset=-1, shuffle=0, background: Path | None = None,
                     text_side="right", seen=(), soft=True, what="both", short=False,
                     language="en", hadith_arabic=True, hadith_grade=False, light="day", mood2=None,
                     text_font="elegant") -> tuple[Image.Image, Selection]:
    content = content or load_content(language=language)
    hijri = to_hijri(day, hijri_offset)
    sel = select(short_texts(content) if short else content, day, hijri, mood, shuffle, seen, language, mood2)
    sel.what, sel.hadith_arabic, sel.hadith_grade = what, hadith_arabic, hadith_grade
    sel.font = text_font
    W, H = size

    if background:
        bg, ink = photo_background(background, size, text_side,
                                      FINISH.get(mood, PLAIN) if soft else PLAIN, light)
    else:
        bg, ink = generated_background(size, seed=day.isoformat())
    WHITE, SOFT, MUTED, accent = ink.white, ink.soft, ink.muted, ink.accent
    img = bg.convert("RGBA")
    over = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(over)

    col_w = int(W * 0.36)
    cx = int(W * CENTRES.get(text_side, 0.70))

    y = 0.0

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

    hy, hm, hd = hijri
    line1 = f"{day.strftime('%A').upper()}  ·  {hd} {HIJRI_MONTHS[hm - 1].upper()} {hy}"
    line2 = day.strftime("%d %B %Y").lstrip("0").upper()
    if language == "bn":
        w = bangla_words()
        line1 = f"{w['days'][day.weekday()]}  ·  {bangla_digits(hd)} {w['hijri'][hm - 1]} {bangla_digits(hy)}"
        line2 = f"{bangla_digits(day.day)} {w['months'][day.month - 1]} {bangla_digits(day.year)}"
    if sel.label:
        line2 += "  ·  " + sel.label.upper()
    fonts = text_fonts(language, text_font)

    if sel.what != "both":
        k, total, f_ar, f_text, ar_lines, lines, lh_ar, lh_text, gap, grade = fit_one(d, sel, size)
        f_lab, f_lab2 = fonts["label"](18 * k), fonts["small"](16 * k)
        y = (H - total) / 2
        centered(line1, f_lab, accent + (255,), 2.8 * k)
        y += 35 * k
        centered(line2, f_lab2, MUTED + (255,), 2.1 * k)
        y += 35 * k
        _ornament(d, cx, y + 30 * k, col_w * 0.42, accent, int(7 * k))
        y += (66 if ar_lines else 88) * k  # Arabic letters start lower in their line
        for ln in ar_lines:
            centered(ln, f_ar, WHITE + (255,))
            y += lh_ar
        if ar_lines:
            y += gap
        f_sym = arfont("Amiri-Regular.ttf", f_text.size)
        for ln in lines:
            hadith_line(ln, f_text, f_sym, SOFT + (255,) if ar_lines else WHITE + (235,))
            y += lh_text
        y += gap * 1.1
        centered(sel.shown[0]["ref"].upper(), f_lab2, MUTED + (255,), 2.1 * k)
        for ln in grade:
            y += 28 * k
            centered(ln, f_lab2, accent + (230,), 2.1 * k)
        sel.box = _box(over)
        text_shadow(img, over, ink.dark)
        img.alpha_composite(over)
        return img.convert("RGB"), sel

    u, total, fonts, lines, heights = fit_text(d, sel, size)
    f_lab, f_lab2, f_ar, f_mean, f_had, f_ref = fonts
    ar_lines, mean_lines, had_lines, grade = lines
    lh_ar, lh_mean, lh_had = heights
    f_sym = arfont("Amiri-Regular.ttf", round(27 * u))
    trk, gap = 2.6 * u, 34 * u * (1.2 if language == "bn" else 1)

    y = (H - total) / 2
    centered(line1, f_lab, accent + (255,), trk)
    y += f_lab.size * 1.8
    centered(line2, f_lab2, MUTED + (255,), trk * 0.8)
    y += f_lab2.size * 1.6 + gap * 1.4

    for ln in ar_lines:
        centered(ln, f_ar, WHITE + (255,))
        y += lh_ar
    y += gap * 0.9
    for ln in mean_lines:
        centered(ln, f_mean, SOFT + (255,))
        y += lh_mean
    y += gap * 0.5
    centered(sel.ayah["ref"].upper(), f_ref, MUTED + (255,), trk * 0.8)
    y += f_ref.size + gap * 1.6

    _ornament(d, cx, y + 7 * u, col_w * 0.42, accent, int(7 * u))
    y += 14 * u + gap * 1.1

    about = sel.hadith_reason if sel.mood and sel.hadith_reason in (sel.mood, mood2) else None
    head, of_mood = "HADITH", (about or "").upper()
    if language == "bn":
        head, of_mood = bangla_words()["hadith"], bangla_words()["labels"].get(about)
    centered(head + (f"  ·  {of_mood}" if of_mood else ""),
             f_lab, accent + (230,), trk)
    y += f_ref.size * 1.8
    for ln in had_lines:
        hadith_line(ln, f_had, f_sym)
        y += lh_had
    y += gap * 0.5
    centered(sel.hadith["ref"].upper(), f_ref, MUTED + (255,), trk * 0.8)
    for ln in grade:
        y += f_ref.size * 1.7
        centered(ln, f_ref, accent + (230,), trk * 0.8)

    sel.box = _box(over)
    text_shadow(img, over, ink.dark)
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
