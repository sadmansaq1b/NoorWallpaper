"""Draw Noor's logo: an n that ends in the bowl of the Arabic noon, as a reed pen would write it.

  python tools/make_icon.py     writes docs/logo.svg, packaging/noor.ico, packaging/noor.png
                                and the Android launcher icon

Every stroke is a curve that a slanted nib is pulled along, so its outline is that curve moved by half
a nib to each side.
"""
import math
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "android" / "app" / "src" / "main" / "res"
NIGHT, CREAM, GOLD = "#0D1729", "#F4F0E6", "#E3C27C"
ANGLE = math.radians(42)
STROKES = [  # on a 120 x 120 tile
    ((20, 40), (20, 53), (20, 67), (20, 80)),
    ((20, 56), (30, 38), (54, 27), (54, 50)),
]
# The bowl of the noon. Here the pen is rolled and lifted: at each point, its angle and how much of it writes.
BOWL = ((54, 50), (54, 86), (84, 98), (101, 57))
ROLL = ((42, 1), (42, 1), (112, .95), (155, .22))
DOT = (78, 46)


def part(p, a, b):
    """The piece of a Bezier curve from a to b."""
    def at(r, s, t):
        q = [((1 - r) * x + r * X, (1 - r) * y + r * Y) for (x, y), (X, Y) in zip(p, p[1:])]
        q = [((1 - s) * x + s * X, (1 - s) * y + s * Y) for (x, y), (X, Y) in zip(q, q[1:])]
        (x, y), (X, Y) = q
        return (1 - t) * x + t * X, (1 - t) * y + t * Y
    return at(a, a, a), at(a, a, b), at(a, b, b), at(b, b, b)


def bands(nib):
    """Outlines as (curves, curves back): cut where a stroke runs along the nib, because it turns over there."""
    dx, dy = nib / 2 * math.cos(ANGLE), -nib / 2 * math.sin(ANGLE)
    out = []
    for p in STROKES:
        def side(t):
            v = [3 * ((1 - t) ** 2 * (p[1][k] - p[0][k]) + 2 * (1 - t) * t * (p[2][k] - p[1][k]) + t * t * (p[3][k] - p[2][k]))
                 for k in (0, 1)]
            return v[0] * dy - v[1] * dx
        cuts = [0] + [i / 400 for i in range(1, 400) if side((i - 1) / 400) * side(i / 400) < 0] + [1]
        for a, b in zip(cuts, cuts[1:]):
            q = part(p, max(0, a - .012), min(1, b + .012))  # a little over the cut, so no seam shows
            out.append(([[(x - dx, y - dy) for x, y in q]], [[(x + dx, y + dy) for x, y in reversed(q)]]))
    lift = [(nib / 2 * w * math.cos(math.radians(a)), -nib / 2 * w * math.sin(math.radians(a))) for a, w in ROLL]
    there, back = out[-1]  # the arch runs on into the bowl as one outline
    there.append([(x - i, y - j) for (x, y), (i, j) in zip(BOWL, lift)])
    back.insert(0, [(x + i, y + j) for (x, y), (i, j) in zip(BOWL, lift)][::-1])
    return out


def shapes(nib, dot):
    """(colour, SVG path) for each part of the logo."""
    def n(*points):
        return " ".join(f"{x:.2f},{y:.2f}" for x, y in points)
    def run(curves):
        return n(curves[0][0]) + "".join(f" C{n(*c[1:])}" for c in curves)
    x, y = DOT
    return [(CREAM, f"M{run(a)} L{run(b)} Z") for a, b in bands(nib)] + [
        (GOLD, f"M{n((x, y - dot))} L{n((x + dot, y), (x, y + dot), (x - dot, y))} Z")]


def picture(size, nib=15, dot=9.5, edge=0.0):
    """The tile as an image, drawn large and made smaller. edge: empty room around it, as macOS wants."""
    big = max(1024, size * 4)
    img = Image.new("RGBA", (big, big))
    d = ImageDraw.Draw(img)
    s = big * (1 - 2 * edge) / 120
    o = big * edge
    d.rounded_rectangle((o, o, big - o - 1, big - o - 1), 27 * s, fill=NIGHT)

    def line(p):
        return [tuple(o + s * sum(w * q[k] for w, q in zip(((1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3), p))
                      for k in (0, 1)) for t in (i / 60 for i in range(61))]
    for a, b in bands(nib):
        a, b = [q for c in a for q in line(c)], [q for c in b for q in line(c)][::-1]
        for i in range(len(a) - 1):
            d.polygon([a[i], a[i + 1], b[i + 1], b[i]], fill=CREAM, outline=CREAM)
    x, y = DOT
    d.polygon([(o + s * X, o + s * Y) for X, Y in ((x, y - dot), (x + dot, y), (x, y + dot), (x - dot, y))], fill=GOLD)
    return img.resize((size, size), Image.LANCZOS)


def small(size):
    """Tiny icons get a wider nib and a bigger dot."""
    return picture(size, 19, 11.5) if size <= 24 else picture(size, 17, 10.5) if size <= 48 else picture(size)


def vector(colours):
    """The launcher icon: the logo inside the circle that every Android launcher shows."""
    k = 0.56
    paths = "\n".join(f'        <path android:fillColor="{colours.get(c, c)}" android:pathData="{d}" />' for c, d in shapes(15.5, 10))
    return f'''<?xml version="1.0" encoding="utf-8"?>
<!-- Made by tools/make_icon.py -->
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="108dp"
    android:height="108dp"
    android:viewportWidth="108"
    android:viewportHeight="108">
    <group android:scaleX="{k}" android:scaleY="{k}" android:translateX="{54 - 60 * k:.2f}" android:translateY="{54 - 60 * k:.2f}">
{paths}
    </group>
</vector>
'''


def main():
    def write(path, text):
        path.write_text(text, encoding="utf-8", newline="\n")
        print(path.relative_to(ROOT))
    write(ROOT / "docs" / "logo.svg",
          '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" width="120" height="120">\n<title>Noor Wallpaper</title>\n'
          f'<rect width="120" height="120" rx="27" fill="{NIGHT}"/>\n'
          + "\n".join(f'<path fill="{c}" d="{d}"/>' for c, d in shapes(15, 9.5)) + "\n</svg>\n")
    write(RES / "drawable" / "logo.xml", vector({}))
    sizes = [16, 24, 32, 48, 64, 128, 256]
    pics = [small(s) for s in sizes]
    pics[-1].save(ROOT / "packaging" / "noor.ico", sizes=[(s, s) for s in sizes], append_images=pics[:-1])
    picture(512, edge=.082).save(ROOT / "packaging" / "noor.png", optimize=True)
    print("packaging/noor.ico\npackaging/noor.png")


if __name__ == "__main__":
    main()
