"""Make the photos in sources/photos.json small enough to ship: WebP, at most 2560 px wide.

    python get_backgrounds.py --moods
    python tools/pack_photos.py              # -> build/photos, which packaging/noor.spec puts in the app

build_app.py and build_android_assets.py run this by themselves. Photos already made are kept.
"""
import concurrent.futures as cf
import io
import json
import os
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent


def listed() -> list[dict]:
    return json.loads((ROOT / "sources" / "photos.json").read_text(encoding="utf-8"))


def name_of(p: dict) -> Path:
    """Where the download is, in backgrounds/. In the app it ends in .webp."""
    return Path("" if p["mood"] == "general" else p["mood"]) / p["file"]


def pack(src: Path, dest: Path, tall: bool, most: int) -> int:
    """Save it as WebP of at most `most` bytes if that still looks good. tall keeps the middle, as
    wide as a tablet needs."""
    if dest.exists():
        return dest.stat().st_size
    with Image.open(src) as im:
        im = im.convert("RGB")
    if tall:
        w = min(im.width, round(im.height * 0.8))
        left = (im.width - w) // 2
        im = im.crop((left, 0, left + w, im.height))
    wide = 1920 if tall else 2560
    if im.width > wide:
        im = im.resize((wide, round(im.height * wide / im.width)), Image.LANCZOS)
    for quality in (84, 76, 68):  # a smooth sky is small and shows every loss; a busy photo hides it
        out = io.BytesIO()
        im.save(out, "WEBP", quality=quality, method=4)
        if out.tell() <= most:
            break
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".part")
    tmp.write_bytes(out.getvalue())
    tmp.replace(dest)
    return out.tell()


def pack_all(photos: list[dict], out: Path, tall=False, most=330_000) -> int:
    """Total size in bytes."""
    jobs = []
    for p in photos:
        src = ROOT / "backgrounds" / (Path("phone") / p["file"] if tall and "riwaq" in p else name_of(p))
        if not src.exists():
            raise SystemExit(f"missing {src}: run python get_backgrounds.py --moods" + (" --phone" if tall else ""))
        jobs.append((src, (out / name_of(p)).with_suffix(".webp"), tall, most))
    wanted = {j[1] for j in jobs}
    for old in out.rglob("*.webp") if out.exists() else []:
        if old not in wanted:
            old.unlink()
    with cf.ThreadPoolExecutor(max(1, (os.cpu_count() or 2) - 1)) as ex:  # Pillow lets other threads run meanwhile
        return sum(ex.map(lambda j: pack(*j), jobs))


def main():
    photos = listed()
    size = pack_all(photos, ROOT / "build" / "photos")
    print(f"{len(photos)} photos, {size / 1e6:.0f} MB")


if __name__ == "__main__":
    sys.exit(main())
