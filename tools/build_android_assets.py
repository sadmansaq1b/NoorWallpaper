"""Prepare what the Android app takes from the rest of the repo: texts, fonts and photos.

    python get_backgrounds.py --moods
    python tools/build_android_assets.py
    cd android && gradle assembleDebug        (or open the android folder in Android Studio)

Photos are cropped to the middle, as wide as a tablet needs, which halves the size of the app.
Also writes the picks this version of wallpaper_core.py makes, for the app's SelfTest to compare.
"""
import datetime as dt
import json
import shutil
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import wallpaper_core as core  # noqa: E402
from engine import MOODS  # noqa: E402

SRC = ROOT / "android" / "app" / "src"


def photos(out: Path) -> int:
    total = 0
    for p in json.loads((ROOT / "sources" / "photos.json").read_text(encoding="utf-8")):
        name = Path("" if p["mood"] == "general" else p["mood"]) / p["file"]
        im = Image.open(ROOT / "backgrounds" / name)
        w = min(im.width, round(im.height * 0.8))
        left = (im.width - w) // 2
        dest = out / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        im.convert("RGB").crop((left, 0, left + w, im.height)).save(dest, quality=88, optimize=True)
        total += dest.stat().st_size
    return total


def golden() -> list[dict]:
    """Three years of days in a row for each mood and none, some with a shuffle, with what was seen before."""
    content = core.load_content()
    cases = []
    for n, mood in enumerate([None, *MOODS]):
        seen: list[str] = []
        day = dt.date(2026, 1, 1) + dt.timedelta(days=n * 7)
        for i in range(1100):
            day += dt.timedelta(days=1)
            shuffle, offset = (i % 5 == 4) + (i % 11 == 10), (-1, 0, -1, 1)[i % 4]
            hijri = core.to_hijri(day, offset)
            s = core.select(content, day, hijri, mood, shuffle, seen)
            if i % 7 == 0 or i > 1090 or i < 20:  # enough, and the file stays small
                cases.append({"day": day.isoformat(), "mood": mood or "", "shuffle": shuffle, "offset": offset,
                              "seen": list(seen),
                              "want": "|".join(["-".join(map(str, hijri)), s.ayah["id"], s.ayah_reason,
                                                s.hadith["id"], s.hadith_reason, s.label or ""])})
            seen += [s.ayah["id"], s.hadith["id"]]
            seen = seen[-3000:]
    return cases


def main():
    out = SRC / "main" / "assets"
    if out.exists():
        shutil.rmtree(out)
    (out / "fonts").mkdir(parents=True)
    for f in ("content.json", "library.json", "LICENSE", "NOTICE.md"):
        shutil.copyfile(ROOT / f, out / f)
    for f in (ROOT / "fonts").iterdir():  # with their licences
        shutil.copyfile(f, out / "fonts" / f.name)
    size = photos(out / "backgrounds")
    test = SRC / "androidTest" / "assets"
    test.mkdir(parents=True, exist_ok=True)
    cases = golden()
    (test / "golden.json").write_text(json.dumps(cases, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"photos {size / 1e6:.0f} MB, {len(cases)} test cases, {(test / 'golden.json').stat().st_size / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
