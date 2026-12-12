"""CI guard: content.json must be exactly what build_content.py produces from quran.json.

This is how the project keeps the Arabic honest. Nobody edits content.json by hand;
add ayat and hadith in build_content.py, run it, and commit both files.
Also checks that every ayah renders without missing glyphs.

Run from the repo root:  python tools/check_content.py
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))

committed = json.loads((ROOT / "content.json").read_text(encoding="utf-8"))

import build_content  # noqa: E402  (reads quran.json from the cwd)

built = json.loads(json.dumps(build_content.build(), ensure_ascii=False))
errors = []
if built != committed:
    errors.append("content.json does not match build_content.py output. "
                  "Edit build_content.py, run `python build_content.py`, and commit both files.")

# every ayah must shape with no .notdef glyphs, and ids/tags must be sane
import wallpaper_core as core  # noqa: E402

f = core.arfont("AmiriQuran.ttf", 46)
valid = set(core.OCCASION_LABELS) | {"general", "anxious", "sad", "angry", "lonely", "unmotivated",
                                     "overwhelmed", "rizq", "grateful", "hopeful", "driven"}
for kind in ("ayat", "hadith"):
    for x in built[kind]:
        bad = set(x["tags"]) - valid
        if bad:
            errors.append(f"{x['id']}: unknown tags {sorted(bad)}")
        if kind == "ayat" and any(i.codepoint == 0 for i, _ in f.shape(x["arabic"])):
            errors.append(f"{x['id']} ({x['ref']}): Arabic has characters the font cannot draw")

if errors:
    print("\n".join("FAIL: " + e for e in errors))
    sys.exit(1)
print(f"OK: {len(built['ayat'])} ayat, {len(built['hadith'])} hadith, all glyphs render")
