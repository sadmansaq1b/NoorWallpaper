"""Work out the colours and the feel of every wallpaper, for the moodboard: sources/looks.json.

    python get_backgrounds.py --moods
    python tools/describe_photos.py

Run it after changing sources/photos.json or wallpapers/. A look is like "blue teal quiet dark clear".
"clear" means that text stands out on it by its colour alone, so it may come up as the wallpaper of a day, and "cover" that
it may stand for a whole category.
"""
import colorsys
import concurrent.futures as cf
import json
import sys
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps, ImageStat

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))
from pack_photos import listed, name_of  # noqa: E402
from wallpaper_core import Tones, best_side  # noqa: E402

HUES = ((15, "rose"), (68, "gold"), (155, "green"), (198, "teal"), (236, "blue"), (300, "violet"), (361, "rose"))


def look_of(path: Path) -> tuple[list[str], float, float, float, bool]:
    """Its colours, how much is going on in it, how light it is (0 to 255) how well text stands out on it,
    and whether its middle is worth showing on its own."""
    with Image.open(path) as im:
        im.draft("RGB", (640, 640))
        im = im.convert("RGB")
        screen = ImageOps.fit(im, (480, 270), Image.BOX)
        im.thumbnail((320, 320))
    grey = im.convert("L")
    edges = grey.filter(ImageFilter.FIND_EDGES).crop((2, 2, grey.width - 2, grey.height - 2))
    middle = ImageStat.Stat(ImageOps.fit(grey, (120, 150)))
    share, strength = {}, 0.0
    small = im.resize((48, 48), Image.BOX)
    for r, g, b in small.get_flattened_data() if hasattr(small, "get_flattened_data") else small.getdata():
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        weight = s * (0.3 + v)
        strength += s * v
        name = next(n for top, n in HUES if h * 360 < top)
        share[name] = share.get(name, 0) + weight
    total = sum(share.values()) or 1
    colours = [n for n, w in sorted(share.items(), key=lambda x: -x[1]) if w / total >= 0.27]
    if strength / 48 ** 2 < 0.07:
        colours = ["grey"]
    return colours, ImageStat.Stat(edges).mean[0], ImageStat.Stat(grey).mean[0], Tones(screen, best_side(screen)).clear(), middle.stddev[0] > 38 and middle.mean[0] > 60


def main():
    files = {Path(p["file"]).stem: ROOT / "backgrounds" / name_of(p) for p in listed()}
    for shape in ("phone", "desktop"):  # the wide one counts, where there are both
        files.update({p.stem: p for p in (ROOT / "wallpapers" / shape).rglob("*.jpg")})
    with cf.ThreadPoolExecutor(6) as ex:
        looks = dict(zip(files, ex.map(look_of, files.values())))
    calm = sorted(e for _, e, *_ in looks.values())[len(looks) * 2 // 5]
    out = {}
    for name, (colours, edges, light, clear, cover) in sorted(looks.items()):
        out[name] = " ".join(colours + ["quiet"] * (edges <= calm) + ["bright"] * (light >= 140) + ["dark"] * (light <= 70) + ["clear"] * (clear >= 2.8) + ["cover"] * cover)
    text = ",\n".join(f" {json.dumps(k)}: {json.dumps(v)}" for k, v in out.items())
    (ROOT / "sources" / "looks.json").write_text("{\n" + text + "\n}\n", encoding="utf-8", newline="\n")
    print(len(out), "wallpapers", {w: sum(w in v.split() for v in out.values()) for w in "blue teal green gold rose violet grey quiet bright dark clear cover".split()})


if __name__ == "__main__":
    main()
