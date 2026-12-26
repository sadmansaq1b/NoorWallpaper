"""Noor's own icons, the same as in the Android app: a line like the bowl of the letter noon, and
one dot of light. Drawn with Pillow from SVG path data on a 24 x 24 grid."""
from __future__ import annotations

import math
import re

from PIL import Image, ImageDraw

LINE = (244, 240, 230)
GOLD = (216, 182, 112)

_CLOUD = "M7,14.5a4,4 0,0 1,-0.4 -8a5.5,5.5 0,0 1,10.6 1.2a3.5,3.5 0,0 1,0.3 6.8z"
_LOW_CLOUD = "M6.5,19.5a3.5,3.5 0,0 1,-0.3 -7a4.8,4.8 0,0 1,9.2 1a3,3 0,0 1,0.3 6z"
ICONS = {  # name: (line, centre and radius of the dot)
    "add": ("M12,5V19M5,12H12", (18.2, 12, 1.9)),
    "copy": ("M9,11.5A2.5,2.5 0,0 1,11.5 9H17.5A2.5,2.5 0,0 1,20 11.5V17.5A2.5,2.5 0,0 1,17.5 20H11.5"
             "A2.5,2.5 0,0 1,9 17.5ZM5,14.5A2,2 0,0 1,4 12.8V6.5A2.5,2.5 0,0 1,6.5 4H10", (14.2, 4.6, 1.9)),
    "heart": ("M12,19.5C8,16.5 4,13.3 4,9.3C4,6.6 6,4.8 8.2,4.8C9.8,4.8 11.2,5.7 12,7.2C12.8,5.7 14.2,4.8 15.8,4.8"
              "C18,4.8 20,6.6 20,9.3C20,13.3 16,16.5 12,19.5Z", None),
    "photos": ("M20,12.5V16.5A3.5,3.5 0,0 1,16.5 20H7.5A3.5,3.5 0,0 1,4 16.5V7.5A3.5,3.5 0,0 1,7.5 4H12"
               "M4.5,17L9.5,12L16,19.5", (17.5, 6.5, 1.9)),
    "read": ("M12,11C9.5,9 7,8.5 4,8.5V18.5C7,18.5 9.5,18.8 12,20.5C14.5,18.8 17,18.5 20,18.5V8.5"
             "C17,8.5 14.5,9 12,11ZM12,11V20.5", (12, 5.2, 1.9)),
    "save": ("M12,10V15.5M8.5,12.5L12,16L15.5,12.5M4,16C4.5,19 7,20 12,20C17,20 19.5,19 20,16", (12, 5.5, 1.9)),
    "settings": ("M4,8H11M17,8H20M4,16H20", (14, 8, 1.9)),
    "shuffle": ("M4,7H6.5C12,7 11.5,17 17,17H20M4,17H6.5C8.2,17 9.3,16 10.1,14.7M17.5,14.5L20,17L17.5,19.5",
                (17.5, 7, 1.9)),
    "today": ("M4,11.5C4,17 7.5,20 12,20C16.5,20 20,17 20,11.5", (12, 9, 2.4)),
    "widget": ("M14.5,4.4A8,8 0,1 0,19.6 9.5M12,8V12.2L14.8,14", (18.7, 5.3, 1.9)),
    "cloud": ("M7,18.5a4,4 0,0 1,-0.4 -8a5.5,5.5 0,0 1,10.6 1.2a3.5,3.5 0,0 1,0.3 6.8z", None),
    "cloud_moon": (_LOW_CLOUD + "M18.6,11.6a4.8,4.8 0,0 0,3 -2.7a4.2,4.2 0,0 1,-5.4 -5.4a4.8,4.8 0,0 0,-3 3.6", None),
    "cloud_sun": (_LOW_CLOUD + "M12.8,8a3.4,3.4 0,1 1,5.4 2.8M16.2,1.8v1M21.4,8h1M20.6,3.6l-0.7,0.7M11.8,3.6l0.7,0.7", None),
    "fog": ("M4,8h16M6,12h14M4,16h12", None),
    "moon": ("M19.5,14.5a8,8 0,1 1,-10 -10a6.5,6.5 0,0 0,10 10z", None),
    "rain": (_CLOUD + "M8.5,17.5l-1,3M12.5,17.5l-1,3M16.5,17.5l-1,3", None),
    "snow": (_CLOUD + "M8,18v0.01M12,18v0.01M16,18v0.01M10,21v0.01M14,21v0.01", None),
    "storm": (_CLOUD + "M12.8,12.5l-2.6,4.5h3.6l-2,4", None),
    "sun": ("M8,12a4,4 0,1 0,8 0a4,4 0,1 0,-8 0M12,3v2M12,19v2M3,12h2M19,12h2M5.6,5.6l1.4,1.4M17,17l1.4,1.4"
            "M5.6,18.4l1.4,-1.4M17,7l1.4,-1.4", None),
}


def _arc(x1, y1, rx, ry, large, sweep, x2, y2):
    """Points on an SVG arc without rotation (SVG 1.1, F.6.5)."""
    dx, dy = (x1 - x2) / 2, (y1 - y2) / 2
    grow = math.sqrt(max(1, (dx / rx) ** 2 + (dy / ry) ** 2))
    rx, ry = rx * grow, ry * grow
    a = (rx * dy) ** 2 + (ry * dx) ** 2
    k = math.sqrt(max(0, ((rx * ry) ** 2 - a) / a)) if a else 0
    if large == sweep:
        k = -k
    cx, cy = k * rx * dy / ry + (x1 + x2) / 2, -k * ry * dx / rx + (y1 + y2) / 2
    start = math.atan2((y1 - cy) / ry, (x1 - cx) / rx)
    turn = math.atan2((y2 - cy) / ry, (x2 - cx) / rx) - start
    if sweep and turn < 0:
        turn += 2 * math.pi
    elif not sweep and turn > 0:
        turn -= 2 * math.pi
    return [(cx + rx * math.cos(start + turn * i / 24), cy + ry * math.sin(start + turn * i / 24)) for i in range(1, 25)]


def _lines(path):
    """The path as lists of points. Knows M L H V C A Z, large and small."""
    tokens = re.findall(r"[A-Za-z]|-?\d*\.?\d+", path)
    out, i, cmd, x, y = [], 0, "", 0.0, 0.0

    def number():
        nonlocal i
        i += 1
        return float(tokens[i - 1])
    while i < len(tokens):
        if tokens[i].isalpha():
            cmd = tokens[i]
            i += 1
        ox, oy = (x, y) if cmd.islower() else (0, 0)
        c = cmd.upper()
        if c == "Z":
            out[-1].append(out[-1][0])
            x, y = out[-1][0]
        elif c in "ML":
            x, y = ox + number(), oy + number()
            if c == "M":
                out.append([(x, y)])
            else:
                out[-1].append((x, y))
        elif c == "H":
            x = ox + number()
            out[-1].append((x, y))
        elif c == "V":
            y = oy + number()
            out[-1].append((x, y))
        elif c == "C":
            p = [(x, y)] + [(ox + number(), oy + number()) for _ in range(3)]
            for n in range(1, 25):
                t = n / 24
                w = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3)
                out[-1].append(tuple(sum(a * q[j] for a, q in zip(w, p)) for j in (0, 1)))
            x, y = p[3]
        elif c == "A":
            rx, ry, _, large, sweep = (number() for _ in range(5))
            ex, ey = ox + number(), oy + number()
            out[-1] += _arc(x, y, rx, ry, bool(large), bool(sweep), ex, ey)
            x, y = ex, ey
    return out


def icon(name: str, size: int, line=LINE, dot=GOLD, fill=False) -> Image.Image:
    """A square RGBA picture. With fill its shape is filled in too."""
    path, spot = ICONS[name]
    over = 4
    k = size * over / 24
    out = Image.new("RGBA", (size, size), (*line, 0))

    def layer(paint, colour):
        mask = Image.new("L", (size * over, size * over))
        paint(ImageDraw.Draw(mask))
        out.alpha_composite(Image.composite(Image.new("RGBA", out.size, (*colour, 255)), Image.new("RGBA", out.size, (*colour, 0)),
                                            mask.resize(out.size, Image.BOX)))

    def strokes(d):
        w = 1.7 * k
        for pts in _lines(path):
            pts = [(px * k, py * k) for px, py in pts]
            if fill:
                d.polygon(pts, fill=255)
            d.line(pts, fill=255, width=round(w))
            for px, py in pts:  # round ends and corners
                d.ellipse([px - w / 2, py - w / 2, px + w / 2, py + w / 2], fill=255)
    layer(strokes, line)
    if spot:
        x, y, r = (v * k for v in spot)
        layer(lambda d: d.ellipse([x - r, y - r, x + r, y + r], fill=255), dot)
    return out
