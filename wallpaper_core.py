"""Noor Wallpaper: core (platform-independent).

render_wallpaper(day, mood, size, ...) -> PIL.Image
Windows glue (set wallpaper, startup, mood picker, daemon) lives elsewhere.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import random
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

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
def load_content(path: Path = ROOT / "content.json"):
    return json.loads(path.read_text(encoding="utf-8"))


def _pick(pool, seed):
    return random.Random(seed).choice(pool) if pool else None


def _pool(items, tag):
    return [x for x in items if tag in x["tags"]]


@dataclass
class Selection:
    ayah: dict
    hadith: dict
    occasions: list = field(default_factory=list)
    mood: str | None = None
    ayah_reason: str = "general"
    hadith_reason: str = "general"


def select(content, day: dt.date, hijri, mood: str | None, shuffle: int = 0) -> Selection:
    occ = occasions_for(day, hijri)
    # weak occasions (whole-month labels) never override a mood
    strong = [o for o in occ if o not in ("sacred_month", "muharram", "rajab", "shaban", "shawwal", "mon_thu")]
    base = f"{day.isoformat()}|{shuffle}"

    # ayah: strong occasion > mood > weak occasion > general
    ayah_tags = strong + ([mood] if mood else []) + [o for o in occ if o not in strong] + ["general"]
    ayah_reason, ayah = "general", None
    for t in ayah_tags:
        p = _pool(content["ayat"], t)
        if p:
            ayah, ayah_reason = _pick(p, f"{base}|a|{t}"), t
            break

    # hadith: mood > another strong occasion > the ayah's occasion > weak occasion > general
    other_strong = [o for o in strong if o != ayah_reason]
    weak = [o for o in occ if o not in strong and o != ayah_reason]
    hadith_tags = (([mood] if mood else []) + other_strong
                   + ([ayah_reason] if ayah_reason in occ else []) + weak + ["general"])
    hadith_reason, hadith = "general", None
    for t in hadith_tags:
        p = _pool(content["hadith"], t)
        if p:
            hadith, hadith_reason = _pick(p, f"{base}|h|{t}"), t
            break
    return Selection(ayah, hadith, occ, mood, ayah_reason, hadith_reason)


# ── fonts & text helpers ─────────────────────────────────────────────
_font_cache: dict = {}


def font(name: str, size: int):
    key = (name, size)
    if key not in _font_cache:  # Latin only; BASIC layout is enough and identical everywhere
        _font_cache[key] = ImageFont.truetype(str(FONTS / name), size, layout_engine=ImageFont.Layout.BASIC)
    return _font_cache[key]


class ArabicFont:
    """HarfBuzz shaping + FreeType rasterising. Works the same on Windows,
    whether or not Pillow was built with raqm (Amiri Quran requires real shaping)."""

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


def text_w(draw, s, f, tracking=0):
    if isinstance(f, ArabicFont):
        return f.width(s)
    return draw.textlength(s, font=f) + tracking * max(len(s) - 1, 0)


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


def photo_background(path: Path, size, text_side="right"):
    W, H = size
    im = Image.open(path).convert("RGB")
    s = max(W / im.width, H / im.height)
    im = im.resize((math.ceil(im.width * s), math.ceil(im.height * s)), Image.LANCZOS)
    l, t = (im.width - W) // 2, (im.height - H) // 2
    im = im.crop((l, t, l + W, t + H)).convert("RGBA")
    # darken toward the text side for legibility
    shade = Image.new("L", (256, 1))
    for x in range(256):
        u = x / 255 if text_side == "right" else 1 - x / 255
        shade.putpixel((x, 0), int(70 + 130 * max(0, (u - 0.3) / 0.7) ** 1.2))
    mask = shade.resize(size)
    im.alpha_composite(Image.merge("RGBA", (*[Image.new("L", size, 0)] * 3, mask)))
    return im.convert("RGB"), (222, 190, 130)


# ── layout / render ──────────────────────────────────────────────────
WHITE, SOFT, MUTED = (244, 240, 230), (214, 208, 196), (150, 146, 138)


def _ornament(draw, cx, cy, w, accent, s):
    draw.line([(cx - w / 2, cy), (cx - s * 1.8, cy)], fill=accent + (110,), width=max(1, s // 6))
    draw.line([(cx + s * 1.8, cy), (cx + w / 2, cy)], fill=accent + (110,), width=max(1, s // 6))
    for rot in (0, 45):
        pts = [(cx + s * math.cos(math.radians(rot + 45 + 90 * k)),
                cy + s * math.sin(math.radians(rot + 45 + 90 * k))) for k in range(4)]
        draw.polygon(pts, outline=accent + (220,))


def render_wallpaper(day: dt.date, mood: str | None, size=(1920, 1080), *,
                     content=None, hijri_offset=-1, shuffle=0, background: Path | None = None,
                     text_side="right") -> tuple[Image.Image, Selection]:
    content = content or load_content()
    hijri = to_hijri(day, hijri_offset)
    sel = select(content, day, hijri, mood, shuffle)
    W, H = size

    if background:
        bg, accent = photo_background(background, size, text_side)
    else:
        bg, accent = generated_background(size, seed=day.isoformat())
    img = bg.convert("RGBA")
    over = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(over)

    col_w = int(W * 0.36)
    cx = int(W * 0.70) if text_side == "right" else int(W * 0.30)

    for scale in (1.0, 0.92, 0.85, 0.78, 0.72, 0.66, 0.6):
        u = H / 1080 * scale
        f_lab = font("Inter-SemiBold.ttf", round(15 * u))
        f_lab2 = font("Inter-Regular.ttf", round(15 * u))
        f_ar = arfont("AmiriQuran.ttf", round(46 * u))
        f_mean = font("CormorantGaramond-MediumItalic.ttf", round(31 * u))
        f_had = font("CormorantGaramond-Medium.ttf", round(27 * u))
        f_ref = font("Inter-Regular.ttf", round(13 * u))
        f_sym = arfont("Amiri-Regular.ttf", round(27 * u))
        trk = 2.6 * u

        ar_lines = wrap(d, sel.ayah["arabic"], f_ar, col_w)
        mean_lines = wrap(d, "“" + sel.ayah["meaning"] + "”", f_mean, col_w * 0.92)
        had_lines = wrap(d, sel.hadith["text"], f_had, col_w * 0.92)
        lh_ar, lh_mean, lh_had = 2.1 * f_ar.size, 1.32 * f_mean.size, 1.36 * f_had.size
        gap = 34 * u
        total = (f_lab.size * 1.8 + f_lab2.size * 1.6 + gap * 1.4 + len(ar_lines) * lh_ar + gap * 0.9
                 + len(mean_lines) * lh_mean + gap * 0.5 + f_ref.size + gap * 1.6 + 14 * u + gap * 1.1
                 + f_ref.size * 1.8 + len(had_lines) * lh_had + gap * 0.5 + f_ref.size)
        if total <= H * 0.82:
            break

    y = (H - total) / 2

    def centered(s, f, fill, tracking=0.0):
        nonlocal y
        if isinstance(f, ArabicFont):
            f.draw(over, cx - f.width(s) / 2, y, s, fill)
        elif tracking:
            w = text_w(d, s, f, tracking=tracking)
            draw_tracked(d, (cx - w / 2, y), s, f, fill, tracking)
        else:
            d.text((cx - text_w(d, s, f) / 2, y), s, font=f, fill=fill)

    hy, hm, hd = hijri
    weekday = day.strftime("%A").upper()
    centered(f"{weekday}  ·  {hd} {HIJRI_MONTHS[hm - 1].upper()} {hy}", f_lab, accent + (255,), trk)
    y += f_lab.size * 1.8
    sub = day.strftime("%d %B %Y").lstrip("0").upper()
    tag = OCCASION_LABELS.get(sel.ayah_reason) or (f"for when you feel {sel.mood}" if sel.mood else None)
    if tag:
        sub += "  ·  " + tag.upper()
    centered(sub, f_lab2, MUTED + (255,), trk * 0.8)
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

    centered("HADITH" + (f"  ·  {sel.mood.upper()}" if sel.hadith_reason == sel.mood else ""),
             f_lab, accent + (230,), trk)
    y += f_ref.size * 1.8
    for ln in had_lines:
        # ﷺ isn't in the Latin font: draw it with Amiri
        if "ﷺ" in ln:
            parts = ln.split("ﷺ")
            widths = [text_w(d, p, f_had) for p in parts]
            sw = text_w(d, "ﷺ", f_sym)
            x = cx - (sum(widths) + sw * (len(parts) - 1)) / 2
            for i, p in enumerate(parts):
                d.text((x, y), p, font=f_had, fill=WHITE + (235,))
                x += widths[i]
                if i < len(parts) - 1:
                    f_sym.draw(over, x, y - f_had.size * 0.30, "ﷺ", accent + (255,))
                    x += sw
        else:
            centered(ln, f_had, WHITE + (235,))
        y += lh_had
    y += gap * 0.5
    centered(sel.hadith["ref"].upper(), f_ref, MUTED + (255,), trk * 0.8)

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
