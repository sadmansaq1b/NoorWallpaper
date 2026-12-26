"""Prepare what the Android app takes from the rest of the repo: texts, fonts and photos.

    python get_backgrounds.py --moods --phone
    python tools/build_android_assets.py
    cd android && gradle assembleDebug        (or open the android folder in Android Studio)

Only the photos marked "phone" in sources/photos.json, cropped to the middle, so the app stays small.
Also writes the picks this version of wallpaper_core.py makes, for the app's SelfTest to compare.
"""
import datetime as dt
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import wallpaper_core as core  # noqa: E402
from pack_photos import listed, name_of, pack_all  # noqa: E402
from engine import MOODS  # noqa: E402

SRC = ROOT / "android" / "app" / "src"


def photos(out: Path) -> tuple[int, dict]:
    """Copy the photos. Returns their size, and the kind, photographer and page of each."""
    chosen = [p for p in listed() if p.get("phone")]
    total = pack_all(chosen, out, tall=True, most=170_000)
    about = {name_of(p).with_suffix(".webp").as_posix(): [p["kind"], p["by"], "" if "riwaq" in p else p["title"]] for p in chosen}
    own = ROOT / "wallpapers" / "phone"  # Noor's own, already tall
    kinds = json.loads((ROOT / "wallpapers" / "kinds.json").read_text(encoding="utf-8"))
    for p in own.rglob("*.jpg"):
        name = p.relative_to(own)
        (out / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, out / name)
        about[name.as_posix()] = [kinds[p.stem], "Noor", ""]
        total += p.stat().st_size
    return total, about


def golden() -> list[dict]:
    """Three years of days in a row for each mood and none, some with a shuffle, with what was seen before."""
    contents = {language: core.load_content(language=language) for language in ("en", "bn")}
    cases = []
    for n, (language, mood) in enumerate((x, m) for x in contents for m in [None, *MOODS]):
        content = contents[language]
        seen: list[str] = []
        day = dt.date(2026, 1, 1) + dt.timedelta(days=n * 7)
        for i in range(1100):
            day += dt.timedelta(days=1)
            shuffle, offset = (i % 5 == 4) + (i % 11 == 10), (-1, 0, -1, 1)[i % 4]
            hijri = core.to_hijri(day, offset)
            s = core.select(content, day, hijri, mood, shuffle, seen, language)
            if i % 7 == 0 or i > 1090 or i < 20:  # enough, and the file stays small
                cases.append({"language": language, "day": day.isoformat(), "mood": mood or "", "shuffle": shuffle, "offset": offset,
                              "seen": list(seen),
                              "want": "|".join(["-".join(map(str, hijri)), s.ayah["id"], s.ayah_reason,
                                                s.hadith["id"], s.hadith_reason, s.label or ""])})
            seen += [s.ayah["id"], s.hadith["id"]]
            seen = seen[-3000:]
    return cases


def prayers() -> list[dict]:
    """Prayer times, the next one, the light and the days to Ramadan, around the world and the year."""
    import prayer
    stamp = lambda t: t.astimezone(prayer.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    pair = lambda p: f"{p[0]} {stamp(p[1])}" if p else "none"
    cases = []
    for i in range(1500):
        day = dt.date(2026, 1, 1) + dt.timedelta(days=i)
        lat, lon = ((23.71, 90.41), (21.43, 39.83), (51.51, -0.13), (-33.93, 18.42), (40.71, -74.01), (59.33, 18.07), (69.65, 18.96),
                    (-41.29, 174.78))[i % 8]
        method, hanafi = list(prayer.METHODS)[i % 5], i % 3 > 0
        now = dt.datetime(day.year, day.month, day.day, i * 7 % 24, i * 13 % 60, tzinfo=prayer.UTC)
        t = prayer.times(day, lat, lon, method, hanafi)
        cases.append({"day": day.isoformat(), "now": stamp(now), "lat": lat, "lon": lon, "method": method, "hanafi": hanafi,
                      "want": "|".join([",".join(map(stamp, t.values())) if t else "none",
                                        pair(prayer.next_prayer(now, lat, lon, method, hanafi)),
                                        *(" ".join(map(stamp, prayer.fasting(now, lat, lon, method, o) or ())) or "none" for o in (None, -1)),
                                        pair(prayer.light(now, {"lat": lat, "lon": lon})), pair(prayer.light(now, None)),
                                        prayer.ramadan(day, -1)])})
    return cases


def main():
    out = SRC / "main" / "assets"
    if out.exists():
        shutil.rmtree(out)
    (out / "fonts").mkdir(parents=True)
    for f in ("content.json", "library.json", "bangla.json", "words_bn.json", "LICENSE", "NOTICE.md"):
        shutil.copyfile(ROOT / f, out / f)
    for f in (ROOT / "fonts").iterdir():  # with their licences
        shutil.copyfile(f, out / "fonts" / f.name)
    size, about = photos(out / "backgrounds")
    (out / "photos.json").write_text(json.dumps(about, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    test = SRC / "androidTest" / "assets"
    test.mkdir(parents=True, exist_ok=True)
    cases = golden()
    (test / "golden.jsonl").write_text("\n".join(json.dumps(c, ensure_ascii=False, separators=(",", ":")) for c in cases), encoding="utf-8")
    (test / "prayers.json").write_text(json.dumps(prayers()), encoding="utf-8")
    print(f"{len(about)} photos, {size / 1e6:.0f} MB, {len(cases)} test cases, {(test / 'golden.jsonl').stat().st_size / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
