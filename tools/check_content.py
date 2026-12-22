"""CI guard for the texts.

content.json must be exactly what build_content.py produces from quran.json, and the Arabic
in library.json must be exactly quran.json too. This is how the project keeps the Arabic
honest: nobody edits either file by hand. Also checks that every text can be drawn with the
bundled fonts and fits on the screen.

Run from the repo root:  python tools/check_content.py
"""
import json
import os
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))

from PIL import Image, ImageDraw  # noqa: E402

import build_content  # noqa: E402  (reads quran.json from the cwd)
import engine  # noqa: E402
import wallpaper_core as core  # noqa: E402

errors = []
committed = json.loads((ROOT / "content.json").read_text(encoding="utf-8"))
built = json.loads(json.dumps(build_content.build(), ensure_ascii=False))
if built != committed:
    errors.append("content.json does not match build_content.py output. "
                  "Edit build_content.py, run `python build_content.py`, and commit both files.")

# library.json: Arabic and reference must match quran.json for the ayat named in the id
library = json.loads((ROOT / "library.json").read_text(encoding="utf-8"))
for x in library["ayat"]:
    s, a, b = (int(n) if n else None for n in re.fullmatch(r"q(\d+):(\d+)(?:-(\d+))?", x["id"]).groups())
    verses = [build_content.Q[s - 1]["verses"][n - 1]["text"] for n in range(a, (b or a) + 1)]
    ref = f"Surah {build_content.NAMES[s]} {s}:{a}" + (f"–{b}" if b else "")
    if x["arabic"] != " ".join(verses) or x["ref"] != ref:
        errors.append(f"{x['id']}: Arabic or reference differs from quran.json. "
                      "Don't edit library.json; run `python tools/build_library.py`.")

content = core.load_content()
valid = set(core.OCCASION_LABELS) | set(engine.MOODS) | {"general"}
ar = core.arfont("AmiriQuran.ttf", 46)
latin = {n: core.arfont(n, 27) for n in ("CormorantGaramond-Medium.ttf", "CormorantGaramond-MediumItalic.ttf",
                                         "Inter-Regular.ttf")}


def undrawable(name, text):
    """Characters with no glyph, counting ā as a + macron. ﷺ is drawn with Amiri."""
    face = latin[name].ft
    return {c for c in unicodedata.normalize("NFD", text) if c != "ﷺ" and not face.get_char_index(c)}


ids = [x["id"] for k in ("ayat", "hadith") for x in content[k]]
if len(ids) != len(set(ids)):
    errors.append(f"duplicate ids: {sorted({i for i in ids if ids.count(i) > 1})}")
for kind in ("ayat", "hadith"):
    for x in content[kind]:
        if bad := set(x["tags"]) - valid:
            errors.append(f"{x['id']}: unknown tags {sorted(bad)}")
        if kind == "ayat" and any(i.codepoint == 0 for i, _ in ar.shape(x["arabic"])):
            errors.append(f"{x['id']} ({x['ref']}): Arabic has characters the font cannot draw")
        text, name = ((x["meaning"], "CormorantGaramond-MediumItalic.ttf") if kind == "ayat"
                      else (x["text"], "CormorantGaramond-Medium.ttf"))
        if bad := undrawable(name, text) | undrawable("Inter-Regular.ttf", x["ref"].upper()):
            errors.append(f"{x['id']}: fonts cannot draw {sorted(bad)}")

# the longest texts together must still fit the column on a small and a normal screen
for size in ((1366, 768), (1920, 1080)):
    d = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    longest = sorted(content["hadith"], key=lambda x: -len(x["text"]))[:3]
    for a in sorted(content["ayat"], key=lambda x: -len(x["arabic"]) - len(x["meaning"]))[:40]:
        for h in longest:
            total = core.fit_text(d, core.Selection(a, h), size)[1]
            if total > size[1] * 0.92:
                errors.append(f"{a['id']} with {h['id']} is too tall at {size[0]}x{size[1]}")

# and any text alone, in the large letters
for size in ((1366, 768), (1920, 1080)):
    for kind, what in (("ayat", "ayah"), ("hadith", "hadith")):
        for x in sorted(content[kind], key=core.length)[-60:]:
            total = core.fit_one(d, core.Selection(x, x, what=what), size)[1]
            if total > size[1] * 0.94:
                errors.append(f"{x['id']} alone is too tall at {size[0]}x{size[1]} ({total:.0f})")
short = core.short_texts(content)
for m in engine.MOODS:
    for kind in short:
        if (n := sum(m in x["tags"] for x in short[kind])) < 5:
            errors.append(f"only {n} short {kind} for {m}")
if core.MOODS != engine.MOODS:
    errors.append("the moods in wallpaper_core.py and engine.py differ")

if errors:
    print("\n".join("FAIL: " + e for e in errors))
    sys.exit(1)
print(f"OK: {len(content['ayat'])} ayat and {len(content['hadith'])} hadith "
      f"({len(content['ayat']) + len(content['hadith'])} in all), every glyph renders, everything fits")
