"""Download the author's background photos into the backgrounds folder.

The photos are not bundled with Noor Wallpaper: Pexels and Unsplash don't allow them to be
redistributed as a wallpaper pack. This script fetches each one from the photographer's
original listing instead, on your own PC. Credits are in backgrounds/README.md.

    python get_backgrounds.py            # download any that are missing
    python get_backgrounds.py --dest DIR # download somewhere else

Only this script uses the network. The wallpaper engine itself never does.
"""
import argparse
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WIDTH = 2560  # plenty for 1440p screens; keeps the daily render fast
UA = "NoorWallpaper/1.0 (+https://github.com/sadmansaq1b/NoorWallpaper)"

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


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dest", type=Path, default=ROOT / "backgrounds")
    ap.add_argument("--no-browser", action="store_true", help="don't open Unsplash pages")
    args = ap.parse_args()
    args.dest.mkdir(parents=True, exist_ok=True)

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
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
