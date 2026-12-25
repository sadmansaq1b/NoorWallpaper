"""Builds library.json, the large set of ayat and hadith next to the hand-written content.json, and
bangla.json, their published Bangla translations.

What goes in is chosen by hand in sources/:
    picks_quran.txt    passages and their moods
    skip_quran.txt     passages left out after reading them
    picks_hadith.txt   HadeethEnc ids and their moods

The words are never edited here:
    Arabic      quran.json, the same text the rest of the project uses
    meanings    QuranEnc.com, Rowwad Translation Center; Saheeh International where Rowwad's
                text has footnote numbers inside it
    hadith      HadeethEnc.com, the published English title of each hadith, its Arabic title and its grade
    Bangla      the same sites: Rowwad Translation Center for the Qur'an, and the Bangla title and grade
Both sites allow republishing if the text is unchanged and credited, so a passage that would
need editing (footnote numbers, half a sentence, an unclosed quote) is left out instead.

    python tools/build_library.py              # needs internet; the app itself never does
    python tools/build_library.py --cache DIR  # keep the downloads in DIR and reuse them
"""
import argparse
import concurrent.futures as cf
import datetime as dt
import json
import re
import sys
import unicodedata
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
SRC = ROOT / "sources"
QE = "https://quranenc.com/api/v1/translation"
HE = "https://hadeethenc.com/api/v1/hadeeths/one/?language={}&id="
BANGLA = "bengali_rwwad"
TRANSLATIONS = [("english_rwwad", "Rowwad Translation Center"), ("english_saheeh", "Saheeh International")]
MAX_EN, MAX_AR, MAX_BN = 300, 330, 330  # longer passages would shrink the text too far on screen
SENTENCE_END = re.compile(r"[.!?।][\"”’'\])]*$")
BOOKS = [("bukh", "Sahih al-Bukhari"), ("muslim", "Sahih Muslim"), ("t[ei]rm", "Jami' at-Tirmidhi"),
         ("abu da", "Sunan Abi Dawud"), ("nas", "Sunan an-Nasa'i"), ("ibn maj", "Sunan Ibn Majah"),
         ("maa?lik", "Muwatta Malik"), ("ahmad", "Musnad Ahmad"), ("haa?kim", "al-Hakim"),
         ("ibn hebban", "Sahih Ibn Hibban"), ("abu ya", "Musnad Abi Ya'la"), ("ibn jareer", "Ibn Jarir at-Tabari")]


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.load(r)
        except OSError as e:
            if getattr(e, "code", None) == 404:
                return None  # not translated
            if attempt == 2:
                raise


def cached(cache, name, url):
    p = cache / name if cache else None
    if p and p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    data = get(url)
    if p:
        p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


def pick_lines(name):
    for line in (SRC / name).read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            tags, items = line.split("|")
            yield tags.split(), items.split()


def unusable(en, ar):
    first = re.sub(r"^[\W_]+", "", en)[:1]
    return (re.search(r"\d", en) or len(en) > MAX_EN or len(ar) > MAX_AR
            or not SENTENCE_END.search(en) or first.islower()
            or en.count("“") != en.count("”") or en.count('"') % 2 or en.count("[") != en.count("]"))


def build_ayat(cache):
    from build_content import AYAT, NAMES, Q
    skip = set(re.findall(r"^\s*((?:\d+:\d+\s*)+)$", (SRC / "skip_quran.txt").read_text(encoding="utf-8"), re.M))
    skip = {r for line in skip for r in line.split()}
    seen = {(seg[0], seg[1]) for segs, _, _ in AYAT for seg in segs}  # already in content.json
    picks = []
    for tags, refs in pick_lines("picks_quran.txt"):
        for ref in refs:
            s, span = ref.split(":")
            a, *b = (int(x) for x in re.split(r"[-+]", span))
            picks.append((tags, int(s), a, b[0] if b else a, "+" in ref))
    out = []
    for key, who in TRANSLATIONS:
        surahs = sorted({p[1] for p in picks})
        text = surahs_of(cache, key, surahs)
        for tags, s, first, last, whole in picks:
            i = first
            while i <= last:
                j, en = i, text[s, i]
                while j < last and (whole or len(en) < 40 or not SENTENCE_END.search(en)):
                    j += 1
                    en += " " + text[s, j]
                ayat = range(i, j + 1)
                ar = " ".join(Q[s - 1]["verses"][k - 1]["text"] for k in ayat)
                if not ((f"{s}:{i}" in skip and not whole) or any((s, k) in seen for k in ayat) or unusable(en, ar)):
                    seen.update((s, k) for k in ayat)
                    out.append({"id": f"q{s}:{i}" + (f"-{j}" if j > i else ""), "arabic": ar, "meaning": en,
                                "ref": f"Surah {NAMES[s]} {s}:{i}" + (f"–{j}" if j > i else ""),
                                "by": who, "tags": tags})
                i = j + 1
    return sorted(out, key=lambda x: [int(n) for n in re.findall(r"\d+", x["id"])])


def surahs_of(cache, key, numbers):
    """{(surah, ayah): meaning} of one translation."""
    with cf.ThreadPoolExecutor(6) as ex:
        return {(int(v["sura"]), int(v["aya"])): v["translation"].strip()
                for r in ex.map(lambda s: cached(cache, f"{key}_{s}.json", f"{QE}/sura/{key}/{s}"), numbers)
                for v in r["result"]}


def hadiths(cache, language, ids):
    with cf.ThreadPoolExecutor(6) as ex:
        return list(ex.map(lambda i: cached(cache, f"hadith_{language}_{i}.json", HE.format(language) + i), ids))


def book_names(attribution):
    a = unicodedata.normalize("NFKD", attribution.replace("ᾱ", "a").lower())
    a = "".join(c for c in a if not unicodedata.combining(c))
    if "agreed upon" in a:
        return "Sahih al-Bukhari; Sahih Muslim"
    return "; ".join([name for pat, name in BOOKS if re.search(pat, a)][:2])


def build_hadith(cache):
    tags_of = {}
    for tags, ids in pick_lines("picks_hadith.txt"):
        only = "only" in tags
        for i in ids:
            for t in [t for t in tags if t != "only"] + ([] if only else ["general"]):
                if t not in tags_of.setdefault(i, []):
                    tags_of[i].append(t)
    ids = sorted(tags_of, key=int)
    out = []
    for i, r, ar in zip(ids, hadiths(cache, "en", ids), hadiths(cache, "ar", ids)):
        book = book_names(r["attribution"])
        if not book:
            sys.exit(f"hadith {i}: no book name for {r['attribution']!r}")
        out.append({"id": f"he{i}", "text": r["title"].strip(), "ref": f"{book}  ·  HadeethEnc {i}",
                    "grade": r["grade"].strip(), "ar": ar["title"].strip(), "tags": tags_of[i]})
    return out


def build_bangla(cache, lib):
    """The Bangla of whole ayat and of hadith, by id. As in English, what would need editing is left out:
    footnote numbers, half a sentence, or Arabic inside the Bangla."""
    def fine(t):
        return (len(t) <= MAX_BN and not re.search(r"\d|[\u0600-\u06ff]|\n", t)
                and t.count("“") == t.count("”") and t.count("[") == t.count("]"))
    from build_content import AYAT
    wanted = {x["id"]: [int(n) for n in re.findall(r"\d+", x["id"])] for x in lib["ayat"]}
    for i, (segs, _, _) in enumerate(AYAT):
        numbers = sorted({seg[1] for seg in segs})
        if all(len(seg) == 2 for seg in segs) and numbers == list(range(numbers[0], numbers[-1] + 1)):
            wanted[f"a{i + 1:02d}"] = [segs[0][0], numbers[0], numbers[-1]]
    text = surahs_of(cache, BANGLA, sorted({w[0] for w in wanted.values()}))
    ayat = {i: " ".join(text[s, a] for a in range(first, (last or [first])[0] + 1)) for i, (s, first, *last) in wanted.items()}
    ids = [x["id"][2:] for x in lib["hadith"]]
    hadith = {f"he{i}": {"text": r["title"].strip(), "grade": r["grade"].strip()}
              for i, r in zip(ids, hadiths(cache, "bn", ids)) if r}
    return ({i: t for i, t in sorted(ayat.items()) if fine(t) and SENTENCE_END.search(t)},
            {i: r for i, r in hadith.items() if fine(r["text"])})


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cache", type=Path)
    args = ap.parse_args()
    if args.cache:
        args.cache.mkdir(parents=True, exist_ok=True)
    versions = {t["key"]: t["version"] for t in get(f"{QE}s/list/en")["translations"]}
    lib = {
        "about": {
            "retrieved": dt.date.today().isoformat(),
            "meanings": [f"QuranEnc.com, {who}, version {versions[key]}" for key, who in TRANSLATIONS],
            "hadith": "HadeethEnc.com, English and Arabic",
            "terms": "Meanings and hadith are republished unmodified under the terms of QuranEnc.com and "
                     "HadeethEnc.com. Don't edit them. See NOTICE.md.",
        },
        "ayat": build_ayat(args.cache),
        "hadith": build_hadith(args.cache),
    }
    bn_version = next(t["version"] for t in get(f"{QE}s/list/bn")["translations"] if t["key"] == BANGLA)
    bn_ayat, bn_hadith = build_bangla(args.cache, lib)
    bangla = {"about": {**lib["about"], "meanings": f"QuranEnc.com, Rowwad Translation Center, Bangla, version {bn_version}",
                        "hadith": "HadeethEnc.com, Bangla"}, "ayat": bn_ayat, "hadith": bn_hadith}
    pairs = lambda d: ",\n".join(json.dumps(k) + ": " + json.dumps(v, ensure_ascii=False) for k, v in d.items())
    (ROOT / "bangla.json").write_text(
        '{"about": ' + json.dumps(bangla["about"], ensure_ascii=False) + ',\n"ayat": {\n' + pairs(bn_ayat)
        + '\n},\n"hadith": {\n' + pairs(bn_hadith) + "\n}}\n", encoding="utf-8", newline="\n")
    # one entry per line: small file, readable diffs
    rows = lambda xs: ",\n".join(json.dumps(x, ensure_ascii=False) for x in xs)
    (ROOT / "library.json").write_text(
        '{"about": ' + json.dumps(lib["about"], ensure_ascii=False) + ',\n"ayat": [\n' + rows(lib["ayat"])
        + '\n],\n"hadith": [\n' + rows(lib["hadith"]) + "\n]}\n", encoding="utf-8", newline="\n")
    print(len(lib["ayat"]), "ayat,", len(lib["hadith"]), "hadith; in Bangla", len(bn_ayat), "and", len(bn_hadith))


if __name__ == "__main__":
    import os
    os.chdir(ROOT)  # build_content.py reads quran.json from the current folder
    main()
