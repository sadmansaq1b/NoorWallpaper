# Noor Wallpaper

Every day, a new wallpaper with one ayah (Arabic and English) and one hadith.
The picks follow the Hijri date and your mood. Windows only, no admin rights needed.

[![Set Mood: one click and the wallpaper changes](docs/set-mood.webp)](https://github.com/sadmansaq1b/NoorWallpaper/releases/latest/download/NoorWallpaper-promo.mp4)

*One click on Set Mood and the wallpaper changes. Click the animation for the 30-second promo video
([vertical version](https://github.com/sadmansaq1b/NoorWallpaper/releases/latest/download/NoorWallpaper-promo-vertical.mp4)).*

![Wallpaper on a Friday with the anxious mood](previews/preview_2026-11-27_anxious.png)

- 61 ayat and 49 ahadith, tagged by mood and occasion (Jumu'ah, Ayyam al-Bid, Ramadan,
  the last ten nights, both Eids, Arafah, Muharram, Ashura and more)
- Arabic is pulled from a verified Uthmani text by reference, never typed by hand
- Idles at about 0% CPU and 20 MB of RAM. No tray icon, no sound

## Download
Get the zip from the [latest release](https://github.com/sadmansaq1b/NoorWallpaper/releases/latest)
and unzip it somewhere permanent, for example `Documents\NoorWallpaper`. Developers can
`git clone` the repo instead.

## Install
1. Install Python 3.10+ from https://www.python.org/downloads/windows/ and tick "Add python.exe to PATH".
2. Double-click `install.bat`. It installs the libraries, adds the engine to Startup,
   puts a **Set Mood** shortcut on your Desktop, and starts the engine.

`uninstall.bat` removes both shortcuts and stops the engine. Your files stay where they are.

**Set Mood** shows a mood picker. Click a mood and the wallpaper updates straight away.
"Shuffle today's picks" re-rolls today's ayah and hadith. With `mood_resets_daily: true`,
the mood clears each morning.

## Your own backgrounds
Put `.jpg`, `.png` or `.webp` photos in the `backgrounds` folder. The engine picks one photo
per day and never repeats the previous day's photo. It darkens the text side so the text stays
readable. Leave the folder empty to use the generated backgrounds.

No photos ship with the repo. To get the set the author uses, double-click
**`get_backgrounds.bat`**. It downloads 18 photos straight from Pexels into `backgrounds`
(about 11 MB) and opens the one Unsplash photo in your browser so you can save it by hand.
Credits are in [backgrounds/README.md](backgrounds/README.md).

## Settings (`config.json`)
| key | default | meaning |
|---|---|---|
| `hijri_offset` | `-1` | Days added to the Umm al-Qura date. `-1` matches Bangladesh moon sighting. Use `0` for Saudi dates. |
| `text_side` | `"right"` | `"right"` or `"left"` |
| `backgrounds_dir` | `"backgrounds"` | Folder with your photos |
| `check_interval_minutes` | `10` | How often the engine checks for a mood change (the date is checked every minute) |
| `mood_resets_daily` | `true` | Clear the mood each new day |

Changes take effect at the next check. To apply one immediately, run `python engine.py -once`.

## Adding content
Full details, rules and examples are in [CONTRIBUTING.md](CONTRIBUTING.md).

- **Ayah:** add an entry to `AYAT` in `build_content.py`: the reference (surah, ayah, optional
  word range), your English meaning, and tags. Then run `python build_content.py`. The Arabic comes
  from `quran.json`. Never type it into `content.json` by hand.
- **Hadith:** add `(text, reference, tags)` to `HADITH` in `build_content.py` and re-run it.
  Use sunnah.com numbering.
- Tags are moods (`anxious sad angry lonely unmotivated overwhelmed rizq grateful hopeful driven`),
  occasions (`friday mon_thu ayyam_bid ramadan last_ten shawwal eid_fitr dhul_hijjah_10 arafah eid_adha
  muharram ashura rajab shaban sacred_month`) and `general`.

## Handy commands
```
python engine.py -preview 2026-11-27 anxious   # writes previews/preview_2026-11-27_anxious.png
python engine.py -once                         # render and set today's wallpaper now
```
Rendered wallpapers (the last 3 are kept) and `engine.log` are in `%LOCALAPPDATA%\NoorWallpaper\`.
`state.json` (current mood and shuffle) is in this folder.

## Contributing
Pull requests are welcome, especially corrections to hadith references and English meanings.
Read [CONTRIBUTING.md](CONTRIBUTING.md) first. CI checks that `content.json` is built from
`quran.json` and that every ayah renders.

Questions and ideas go in [Discussions](https://github.com/sadmansaq1b/NoorWallpaper/discussions).
Everyone taking part follows the [Code of Conduct](CODE_OF_CONDUCT.md). Report security problems
privately, as described in [SECURITY.md](SECURITY.md).

## Licence
Code: [MIT](LICENSE). Quran text and content: CC BY-SA 4.0, from
[risan/quran-json](https://github.com/risan/quran-json) (Arabic text via quranenc.com).
Fonts: SIL OFL 1.1. Details in [NOTICE.md](NOTICE.md).
