"""Write the credits for sources/photos.json into backgrounds/README.md.

    python tools/list_photos.py
"""
import json
import re
import sys
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from engine import MOODS  # noqa: E402
from library import KINDS  # noqa: E402


def main():
    every = json.loads((ROOT / "sources" / "photos.json").read_text(encoding="utf-8"))
    seen = set()
    for p in every:
        assert p["kind"] in KINDS and p["mood"] in [*MOODS, "general"] and p["licence"] in ("CC0", "Public domain"), p
        stem = Path(p["file"]).stem
        assert stem not in seen, f"{stem} is there twice"
        seen.add(stem)
    photos, riwaq = [p for p in every if "riwaq" not in p], [p for p in every if "riwaq" in p]
    rows = ["| Category | Mood | Photo | Photographer |", "|---|---|---|---|"]
    for p in sorted(photos, key=lambda p: list(KINDS).index(p["kind"])):
        name, by = (re.sub(r"\s+", " ", s).replace("|", "/").replace("[", "(").replace("]", ")") for s in (Path(p["title"]).stem, p["by"]))
        page = "https://commons.wikimedia.org/wiki/File:" + urllib.parse.quote(p["title"].replace(" ", "_"))
        rows.append(f"| {KINDS[p['kind']]} | {'any day' if p['mood'] == 'general' else p['mood']} | [{name}]({page}) | {by} |")
    path = ROOT / "backgrounds" / "README.md"
    text = path.read_text(encoding="utf-8")
    start, end = text.index("## Public-domain photos"), text.index("## The mosque photos the author uses")
    phone = sum(p["phone"] for p in every)
    theirs = ["| Category | Mood | Picture | By |", "|---|---|---|---|"] + [
        f"| {KINDS[p['kind']]} | {'any day' if p['mood'] == 'general' else p['mood']} | {p['title']} | {p['by']} |"
        for p in sorted(riwaq, key=lambda p: list(KINDS).index(p["kind"]))]
    about = f"""## Public-domain photos

{len(every)} pictures, all released under [CC0](https://creativecommons.org/publicdomain/zero/1.0/) (public domain):
{len(photos)} photos from Wikimedia Commons, listed first, and {len(riwaq)} pictures from Riwaq, below them. Many of the photos were first shared on Unsplash
while its photos were still CC0, before June 2017. The list is in `sources/photos.json`; the Android app has {phone} of
them. CC0 doesn't require credit, but the photographers deserve it.

"""
    path.write_text(text[:start] + about + "\n".join(rows) + f"""

### From Riwaq

{len(riwaq)} pictures from [Riwaq](https://github.com/mirza-n-islam/Riwaq), a free wallpaper app by Nayeem Mirza,
whose pictures are released under CC0: its own paintings and architecture, and photos it collected. Thank you.

""" + "\n".join(theirs) + "\n\n" + text[end:], encoding="utf-8", newline="\n")
    print(f"{len(photos)} photos, {phone} of them on phones")


if __name__ == "__main__":
    main()
