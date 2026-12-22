# Noor Wallpaper

Every day, a new wallpaper with one ayah (Arabic and English) and one hadith.
The picks follow the Hijri date and your mood. Windows only, no admin rights needed.

[![Set Mood: one click and the wallpaper changes](docs/set-mood.webp)](https://github.com/sadmansaq1b/NoorWallpaper/releases/latest/download/NoorWallpaper-promo.mp4)

*One click on Set Mood and the wallpaper changes. Click the animation for the 30-second promo video
([vertical version](https://github.com/sadmansaq1b/NoorWallpaper/releases/latest/download/NoorWallpaper-promo-vertical.mp4)).*

![Wallpaper on a Friday with the anxious mood](previews/preview_2026-11-27_anxious.png)

- 1,128 texts: 800 Quran passages and 328 ahadith, tagged by mood and occasion (Jumu'ah,
  Ayyam al-Bid, Ramadan, the last ten nights, both Eids, Arafah, Muharram, Ashura and more).
  It remembers what it has shown, so you see new ones before repeats
- The photo answers your mood: soft pastel light for anxious, warm sun for sad, glowing evenings for
  lonely, open roads for unmotivated. Tender moods also get a softer, warmer finish
- Arabic is pulled from a verified Uthmani text by reference, never typed by hand
- Idles at about 0% CPU and 25 MB of RAM. No tray icon, no sound

## Install
1. Download `NoorWallpaper-Setup-<version>.exe` from the
   [latest release](https://github.com/sadmansaq1b/NoorWallpaper/releases/latest) and open it.
2. Click through. It needs no admin rights and no Python, and comes with 75 photos.

The installer isn't signed, so Windows may say "Windows protected your PC". Choose **More info**,
then **Run anyway**.

- **Update:** run the newer installer. Your settings, history and own photos are kept.
- **Uninstall:** Windows Settings, Apps, Noor Wallpaper. Your files stay in
  `%LOCALAPPDATA%\NoorWallpaper`. Delete that folder too if you don't want them.
- **Coming from the `install.bat` version?** Run its `uninstall.bat` first.

## Using it
**Set Mood** shows a mood picker. Click a mood and the wallpaper updates straight away.
"Shuffle today's picks" re-rolls today's ayah and hadith. The small buttons below it:
- **New photo:** another photo for the same mood, same text
- **Copy text:** copies the ayah and hadith with their references
- **Save image:** keeps a copy of the wallpaper in the `saved` folder
- **Read more:** opens the ayah and the hadith on their source sites, with explanation

With `mood_resets_daily: true`,
the mood clears each morning.

## Your own backgrounds
In the installed app, open **My photos and settings** from the Start menu (under Noor Wallpaper).
The `backgrounds` folder, `config.json` and `saved` are there. When running from source they are
in the repo folder.

Put `.jpg`, `.png` or `.webp` photos in the `backgrounds` folder. The engine picks one photo
per day and avoids recent ones. It darkens the text side as much as each photo needs, so the text
stays readable. The installed app mixes them with the photos it comes with. From source, an empty
folder gives you the generated backgrounds.

For photos that match a mood, put them in a subfolder with the mood's name, for example
`backgrounds\anxious`.

No photos ship with the repo itself. From source, double-click **`get_backgrounds.bat`** to download
75 public-domain photos, most of them sorted by mood, from Wikimedia Commons (about 45 MB) and
18 mosque photos from Pexels (about 11 MB). It opens one Unsplash photo in your browser so you can save it by hand.
Credits are in [backgrounds/README.md](backgrounds/README.md).

## Settings (`config.json`)
| key | default | meaning |
|---|---|---|
| `hijri_offset` | `-1` | Days added to the Umm al-Qura date. `-1` matches Bangladesh moon sighting. Use `0` for Saudi dates. |
| `text_side` | `"right"` | `"right"` or `"left"` |
| `backgrounds_dir` | `"backgrounds"` | Folder with your photos |
| `check_interval_minutes` | `10` | How often the engine checks for a mood change (the date is checked every minute) |
| `mood_resets_daily` | `true` | Clear the mood each new day |
| `photo_follows_mood` | `true` | Use the photos in `backgrounds\<mood>` for that mood |
| `soften_photos` | `true` | Soften and tint the photo to suit the mood. `false` shows photos as they are |

Changes take effect at the next check. From source, `python engine.py -once` applies one immediately.

## Adding content
Full details, rules and examples are in [CONTRIBUTING.md](CONTRIBUTING.md).

- **Ayah:** add an entry to `AYAT` in `build_content.py`: the reference (surah, ayah, optional
  word range), your English meaning, and tags. Then run `python build_content.py`. The Arabic comes
  from `quran.json`. Never type it into `content.json` by hand.
- **Hadith:** add `(text, reference, tags)` to `HADITH` in `build_content.py` and re-run it.
  Use sunnah.com numbering.
- **From the large library:** `library.json` is built by `tools/build_library.py` from the lists in
  `sources/`. The texts come from QuranEnc.com and HadeethEnc.com and must stay word for word.
- Tags are moods (`anxious sad angry lonely unmotivated overwhelmed rizq grateful hopeful driven`),
  occasions (`friday mon_thu ayyam_bid ramadan last_ten shawwal eid_fitr dhul_hijjah_10 arafah eid_adha
  muharram ashura rajab shaban sacred_month`) and `general`.

## Run from source
For developers, or if you prefer not to use the installer. Clone the repo into a permanent folder,
install Python 3.10+ (tick "Add python.exe to PATH") and double-click `install.bat`. It installs the
libraries, adds the engine to Startup and puts **Set Mood** on your Desktop. `uninstall.bat` undoes
that.

```
python engine.py -preview 2026-11-27 anxious   # writes previews/preview_2026-11-27_anxious.png
python engine.py -once                         # render and set today's wallpaper now
```
Rendered wallpapers (the last 3 are kept) and `engine.log` are in `%LOCALAPPDATA%\NoorWallpaper\`.
`state.json` (current mood, shuffle and what was shown before) is in the repo folder.

To build the installer yourself, see the top of [tools/build_windows.py](tools/build_windows.py).

## Contributing
Pull requests are welcome, especially corrections to hadith references and English meanings.
Read [CONTRIBUTING.md](CONTRIBUTING.md) first. CI checks the Arabic against
`quran.json`, and that every text renders and fits.

Questions and ideas go in [Discussions](https://github.com/sadmansaq1b/NoorWallpaper/discussions).
Everyone taking part follows the [Code of Conduct](CODE_OF_CONDUCT.md). Report security problems
privately, as described in [SECURITY.md](SECURITY.md).

## Licence
Code: [MIT](LICENSE). Quran text and content: CC BY-SA 4.0, from
[risan/quran-json](https://github.com/risan/quran-json) (Arabic text via quranenc.com).
Large library: unmodified texts from
[QuranEnc.com](https://quranenc.com) (Rowwad Translation Center, Saheeh International) and
[HadeethEnc.com](https://hadeethenc.com), under those sites' terms. Fonts: SIL OFL 1.1. Details in [NOTICE.md](NOTICE.md).
