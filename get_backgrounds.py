"""Download background photos into the backgrounds folder.

Two sets:
  - The wallpapers that come with Noor: public-domain (CC0) photos from Wikimedia Commons, and the
    CC0 pictures of the Riwaq project, a few for each mood, saved in backgrounds/<mood>/, and some
    for any day, in backgrounds/. The list is sources/photos.json.
  - The author's mosque photos from Pexels and Unsplash. Those sites don't allow their photos to
    be redistributed as a wallpaper pack, so each one is fetched from its original listing.

Credits are in backgrounds/README.md.

    python get_backgrounds.py            # download any that are missing
    python get_backgrounds.py --moods    # only the ones that come with Noor
    python get_backgrounds.py --moods --phone    # and Riwaq's tall ones, for the Android app
    python get_backgrounds.py --dest DIR # download somewhere else

Only this script uses the network. The wallpaper engine itself never does.
"""
import argparse
import concurrent.futures as cf
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WIDTH = 2560  # plenty for 1440p screens; keeps the daily render fast
UA = "Mozilla/5.0 (compatible; background photo downloader)"

# (file name, Pexels photo id, photographer)
PEXELS = [
    ("pexels-adnan55-1439331.jpg", 1439331, "adnan55"),
    ("pexels-afiography-40483736.jpg", 40483736, "afiography"),
    ("pexels-apyfz-39535228.jpg", 39535228, "apyfz"),
    ("pexels-bironsra-6992849.jpg", 6992849, "bironsra"),
    ("pexels-faheem-ahamad-422934800-16550806.jpg", 16550806, "Faheem Ahamad"),
    ("pexels-fatih-turan-63325184-10854694.jpg", 10854694, "Fatih Turan"),
    ("pexels-fatih-turan-63325184-9297241.jpg", 9297241, "Fatih Turan"),
    ("pexels-hamid-mohammad-hossein-zadeh-ha-37404025-30976924.jpg", 30976924, "Hamid Mohammad Hossein Zadeh"),
    ("pexels-imagevain-13398527.jpg", 13398527, "imagevain"),
    ("pexels-intan-payung-3809692-5649468.jpg", 5649468, "Intan Payung"),
    ("pexels-marios-gkortsilas-284432004-13349184.jpg", 13349184, "Marios Gkortsilas"),
    ("pexels-n-sopyan-2158394600-36471171.jpg", 36471171, "N Sopyan"),
    ("pexels-omeraydin-5120692.jpg", 5120692, "Omer Aydin"),
    ("pexels-ramiardilshad-26436662.jpg", 26436662, "Rami Ardilshad"),
    ("pexels-rizwan-khan-83915407-36463798.jpg", 36463798, "Rizwan Khan"),
    ("pexels-sametkaplan-38498729.jpg", 38498729, "Samet Kaplan"),
    ("pexels-scruffy-1665351215-27797400.jpg", 27797400, "scruffy"),
    ("pexels-zumaidi-zainuddin-2379575-6095169.jpg", 6095169, "Zumaidi Zainuddin"),
]

# Unsplash blocks scripted downloads, so these open in the browser for a manual save.
UNSPLASH = [
    ("husien-bisky-7BJLevWXr5c-unsplash.jpg", "7BJLevWXr5c", "Husien Bisky"),
]


def fetch(url: str, dest: Path) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        if not r.headers.get("Content-Type", "").startswith("image/"):
            raise ValueError(f"not an image ({r.headers.get('Content-Type')})")
        data = r.read()
    tmp = dest.with_suffix(".part")
    tmp.write_bytes(data)
    tmp.replace(dest)


def commons_url(title: str) -> str:
    """1920 px wide copy: one of Wikimedia's standard sizes, so it is served from cache."""
    return "https://commons.wikimedia.org/wiki/Special:FilePath/" + urllib.parse.quote(title) + "?width=1920"


RIWAQ = "https://raw.githubusercontent.com/mirza-n-islam/Riwaq/4fa8aa70b83a998b78420ba89b34b47f95f08628/content/"


def riwaq_url(name: str, phone=False) -> str:
    return RIWAQ + (f"phone/wallpapers/{name}-p.jpg" if phone else f"wallpapers/{name}-f.jpg")


def fetch_mood_photo(p: dict, dest: Path) -> tuple[str, int]:
    """The result, and the seconds to wait before trying again (0 if there is no point)."""
    out = (dest if p["mood"] == "general" else dest / p["mood"]) / p["file"]
    if out.exists():
        return "there", 0
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        if "riwaq" not in p:
            fetch(commons_url(p["title"]), out)
        else:
            fetch(riwaq_url(p["riwaq"]), out)
        return "saved", 0
    except urllib.error.HTTPError as e:
        asked = e.headers.get("Retry-After", "")
        wait = int(asked) + 1 if asked.isdigit() else 15
        return f"FAILED ({e})", wait if e.code == 429 or e.code >= 500 else 0
    except Exception as e:  # a dropped connection, for example
        return f"FAILED ({e})", 15


def phone_photos(dest: Path) -> int:
    """Riwaq's own tall cuts, in backgrounds/phone."""
    failed = 0
    (dest / "phone").mkdir(parents=True, exist_ok=True)

    def one(p):
        out = dest / "phone" / p["file"]
        if out.exists():
            return None
        try:
            return fetch(riwaq_url(p["riwaq"], phone=True), out)
        except Exception as e:
            return f"{p['file']}: {e}"
    photos = [p for p in json.loads((ROOT / "sources" / "photos.json").read_text(encoding="utf-8")) if "riwaq" in p and p["phone"]]
    with cf.ThreadPoolExecutor(4) as ex:
        for error in filter(None, ex.map(one, photos)):
            print(" ", error)
            failed += 1
    print(f"  {len(photos)} tall pictures, {failed} failed.\n")
    return failed


def mood_photos(dest: Path) -> int:
    photos = json.loads((ROOT / "sources" / "photos.json").read_text(encoding="utf-8"))
    print(f"{len(photos)} public-domain pictures from Wikimedia Commons and Riwaq")
    done = {"saved": 0, "there": 0}
    failed = 0
    later = []

    def report(p, res):
        if res != "there":
            print(f"  {p['mood']}: {p['file']}  {res}", flush=True)
        done[res] = done.get(res, 0) + 1

    with cf.ThreadPoolExecutor(2) as ex:  # two at a time is what Wikimedia asks for
        for p, (res, wait) in zip(photos, ex.map(lambda p: fetch_mood_photo(p, dest), photos)):
            if wait:
                later.append((p, wait))
            else:
                report(p, res)
                failed += res.startswith("FAILED")
    if later:  # Wikimedia asked to slow down: one at a time, as slowly as it wants
        print(f"  {len(later)} more to fetch slowly, please wait...", flush=True)
        time.sleep(min(120, max(w for _, w in later)))
    for p, _ in later:
        for attempt in range(6):
            res, wait = fetch_mood_photo(p, dest)
            if not wait or wait > 300 or attempt == 5:
                break
            time.sleep(wait * (attempt + 1))
        report(p, res)
        failed += res.startswith("FAILED")
        time.sleep(1)
    print(f"  {done['saved']} downloaded, {done['there']} already there, {failed} failed.\n")
    return failed


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dest", type=Path, default=ROOT / "backgrounds")
    ap.add_argument("--no-browser", action="store_true", help="don't open Unsplash pages")
    ap.add_argument("--moods", action="store_true", help="only the pictures that come with Noor")
    ap.add_argument("--phone", action="store_true", help="also Riwaq's tall pictures, for the Android app")
    args = ap.parse_args()
    args.dest.mkdir(parents=True, exist_ok=True)

    mood_failed = mood_photos(args.dest) + (phone_photos(args.dest) if args.phone else 0)
    if args.moods:
        return 1 if mood_failed else 0

    got = skipped = failed = 0
    for i, (name, pid, who) in enumerate(PEXELS, 1):
        out = args.dest / name
        tag = f"[{i:2}/{len(PEXELS)}] {who}"
        if out.exists():
            print(f"{tag}: already there")
            skipped += 1
            continue
        url = f"https://images.pexels.com/photos/{pid}/pexels-photo-{pid}.jpeg?auto=compress&cs=tinysrgb&w={WIDTH}"
        try:
            fetch(url, out)
            print(f"{tag}: saved {name}")
            got += 1
        except Exception as e:  # network errors, 404s: report and carry on
            print(f"{tag}: FAILED ({e}). Page: https://www.pexels.com/photo/{pid}/")
            failed += 1
        time.sleep(0.3)  # be polite to the CDN

    missing = [(n, pid, who) for n, pid, who in UNSPLASH if not (args.dest / n).exists()]
    print(f"\nDone: {got} downloaded, {skipped} already there, {failed} failed.")
    if missing:
        print("\nUnsplash photos need a manual save (Unsplash blocks scripts):")
        for n, pid, who in missing:
            page = f"https://unsplash.com/photos/{pid}"
            print(f"  {who}: {page}  ->  save into {args.dest}")
            if not args.no_browser:
                webbrowser.open(page)
    print("\nThe engine uses the new photos from the next check, or run: python engine.py -once")
    return 1 if failed or mood_failed else 0


if __name__ == "__main__":
    sys.exit(main())
