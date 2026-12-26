# Contributing

Pull requests are welcome. Corrections to hadith references or English meanings are the
most valuable contributions of all.

## Ground rules
1. **Never type or paste Arabic into `content.json`.** All Quran text comes from `quran.json`
   by reference. CI rebuilds `content.json` and fails if it differs from the committed file.
2. **Hadith references use [sunnah.com](https://sunnah.com) numbering.** If you think a
   reference or wording is wrong, open a *Hadith / ayah correction* issue with a link, or
   send a PR that explains the change. Don't silently "fix" a number.
3. **Never edit `library.json` or `bangla.json`.** Their texts are published by QuranEnc.com and HadeethEnc.com, which
   allow sharing only if nothing is changed. If a text has a mistake, report it to them.
4. **No music or audio.** No sound effects either.
5. **Stay light.** Plain Python, Pillow, HarfBuzz and FreeType. No tray-icon libraries or GUI
   frameworks beyond tkinter. The engine should idle at about 0% CPU.
6. **Keep Arabic shaping on HarfBuzz + FreeType.** Pillow's own Arabic support depends on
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

## Adding from the large library
`sources/` holds hand-made lists, and `tools/build_library.py` turns them into `library.json`:
- `picks_quran.txt`: moods, then passages such as `39:53` or `94:5+6` (`+` keeps them together)
- `picks_hadith.txt`: moods, then HadeethEnc ids (the number at the end of a hadith's web address)
- `skip_quran.txt`: passages left out because they don't stand well alone

Read each text in context before adding it. Then run `python tools/build_library.py` (it needs
internet) and commit the list, `library.json` and `bangla.json` together. Our own Bangla words, such as months and moods, are
in `words_bn.json`: corrections are welcome. Fixing a wrong mood is a one-line change
in these lists, and very welcome.

## Adding a mood photo
The photo should answer the feeling, not mirror it. An anxious person needs comfort, not a storm:

| Mood | What it needs | Look for | Avoid |
|---|---|---|---|
| anxious | comfort | pastel light, still water, soft haze | waves, darkness, sharp peaks |
| sad | warmth | sun through trees, golden fields | rain, grey fog, bare trees |
| lonely | company | lit windows, evening glow, a warm moon | empty roads, cold night skies |
| overwhelmed | room to breathe | one horizon, empty sky or sand | busy detail |
| angry | cooling | leaves, moss, quiet water | red and orange, crashing water |
| unmotivated | a first step | paths and roads with light ahead | dead ends |
| rizq | plenty | fields, terraces, harvest | dry land |
| grateful | beauty | blossom, green valleys | gloom |
| hopeful | dawn | sunrise, light breaking through | sunset storms |
| driven | height | peaks, clear air | fog |

How much each mood is softened and tinted is set in `FINISH` in `wallpaper_core.py`.

Add a line to `sources/photos.json`. Only CC0 or public-domain photos from Wikimedia Commons, with
no people as the subject and calm space on the right for the text. `kind` is its category, one of `KINDS` in
`engine.py`. Set `phone` to `true` only if the middle of the photo works on a tall screen: the Android app takes
about 200, to stay small. Then run `python tools/describe_photos.py`, which finds the colours for the moodboard, and `python tools/list_photos.py`, which writes the credits in `backgrounds/README.md`.

Photos straight from Pexels, Pixabay or Unsplash can't be added: their terms don't allow wallpaper collections.

Noor's own wallpapers are in `wallpapers/`, tall ones for phones and wide ones for computers. Keep the
middle and lower part of a tall one, and the right half of a wide one, calm enough for the words.

## Tags
- Moods: `anxious sad angry lonely unmotivated overwhelmed rizq grateful hopeful driven`
- Occasions: `friday mon_thu ayyam_bid ramadan last_ten shawwal eid_fitr dhul_hijjah_10 arafah
  eid_adha muharram ashura rajab shaban sacred_month`
- `general`: shown on ordinary days

## Ideas that would help
- More content for thin moods and occasions (`shaban`, `ayyam_bid`, `mon_thu`)
- Multi-monitor support (currently renders for the primary screen)
- A review of the mood tags in `sources/` by someone with knowledge of tafsir and hadith
- A dark title bar for the Set Mood window on Windows 10

## The Android app
It is in `android/`, in Kotlin with no libraries, and takes its texts, fonts and photos from the rest of the
repo. `Picks.kt` follows `select()` in `wallpaper_core.py`: change both together. The emulator test compares
them over 2,000 cases.

## Pull requests
What you contribute is shared under the same licence as the part you change: GPL-3.0 for code, see
[NOTICE.md](NOTICE.md) for the rest.

Keep each PR to one change. Include a preview image if you touch the layout, and run
`python tools/check_content.py` before pushing.

## Releasing
1. Raise `VERSION` in `engine.py` and commit.
2. Push a tag with the same number, for example `v1.2.0`. GitHub builds and tests the Windows,
   macOS and Linux installers and puts them in one draft release. A branch named `installers/...` does
   the same without a release, and `android/...` does it for the Android app.
   The APK only goes into the release if the repo has the secrets `ANDROID_KEYSTORE_BASE64` and
   `ANDROID_KEYSTORE_PASSWORD`. Phones accept an update only if it is signed with the same key as before,
   so keep that key and its password safe, and never commit them.
3. Attach the four promo videos to the draft (the README links to two of them in the latest release), check
   the notes, and publish.
