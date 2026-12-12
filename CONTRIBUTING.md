# Contributing

Pull requests are welcome. Corrections to hadith references or English meanings are the
most valuable contributions of all.

## Ground rules
1. **Never type or paste Arabic into `content.json`.** All Quran text comes from `quran.json`
   by reference. CI rebuilds `content.json` and fails if it differs from the committed file.
2. **Hadith references use [sunnah.com](https://sunnah.com) numbering.** If you think a
   reference or wording is wrong, open a *Hadith / ayah correction* issue with a link, or
   send a PR that explains the change. Don't silently "fix" a number.
3. **No music or audio.** No sound effects either.
4. **Stay light.** Plain Python, Pillow, HarfBuzz and FreeType. No tray-icon libraries or GUI
   frameworks beyond tkinter. The engine should idle at about 0% CPU.
5. **Keep Arabic shaping on HarfBuzz + FreeType.** Pillow's own Arabic support depends on
   raqm/fribidi, which is often missing on Windows.

## Setup
```
python -m pip install -r requirements.txt
python engine.py -preview 2026-11-27 anxious     # writes previews/preview_2026-11-27_anxious.png
python tools/check_content.py                    # the same check CI runs
```

## Adding an ayah
Add an entry to `AYAT` in `build_content.py`:
```python
([(94, 5), (94, 6)], "So surely with hardship comes ease. Surely with hardship comes ease.",
 ["anxious", "overwhelmed", "hopeful", "general"]),
```
- A segment is `(surah, ayah)` for the whole ayah, or `(surah, ayah, first_word, end_word)`
  for part of one (0-based word indexes, end exclusive).
- The English is a plain meaning, short enough for a wallpaper.
- Then run `python build_content.py` and commit **both** `build_content.py` and `content.json`.

## Adding a hadith
Add `(text, reference, tags)` to `HADITH` in `build_content.py`, for example
`("...", "Sahih Muslim 2699", ["anxious", "general"])`. Prefer sahih narrations, and give the
reference exactly as sunnah.com shows it.

## Tags
- Moods: `anxious sad angry lonely unmotivated overwhelmed rizq grateful hopeful driven`
- Occasions: `friday mon_thu ayyam_bid ramadan last_ten shawwal eid_fitr dhul_hijjah_10 arafah
  eid_adha muharram ashura rajab shaban sacred_month`
- `general`: shown on ordinary days

## Ideas that would help
- More content for thin moods and occasions (`shaban`, `grateful`, `angry`)
- Multi-monitor support (currently renders for the primary screen)
- Better text contrast over bright photo backgrounds
- A dark title bar for the Set Mood window on Windows 10

## Pull requests
Keep each PR to one change. Include a preview image if you touch the layout, and run
`python tools/check_content.py` before pushing.
