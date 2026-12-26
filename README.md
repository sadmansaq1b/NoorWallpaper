# Noor al-Qalb

*Light of the heart.*

**A reminder on your screen, and nothing running behind it that you would notice.**

Every day, a new wallpaper in Arabic with English or Bangla (বাংলা): a short ayah and a hadith on
computers, one of the two on phones.
The picks follow the Hijri date and your mood. For Windows, macOS, Linux and Android.

Noor is a still picture, not a live wallpaper: no video, no animation, no 3D engine and no browser inside.
It draws your wallpaper, sets it, and goes quiet.

| On Windows, while you work | |
|---|---|
| Memory | about 15 MB, and about 20 MB more with the desktop widget on |
| Processor | about 0% |
| Internet | not needed. Only the widget uses it, to find your city and for weather |
| Account, ads, tracking | none |

It was called Noor Wallpaper until version 1.2.0.

![Choosing the mood Anxious: the wallpaper changes to "So surely with hardship comes ease"](docs/set-mood.webp)

Watch the 30-second video in [English](https://github.com/sadmansaq1b/noor-al-qalb/releases/latest/download/noor-al-qalb-promo-en.mp4) or
[বাংলা](https://github.com/sadmansaq1b/noor-al-qalb/releases/latest/download/noor-al-qalb-promo-bn.mp4).

![Wallpaper on a Friday with the anxious mood](previews/preview_2026-11-27_anxious.png)

![The Noor window: today's wallpaper, the moods, and buttons to shuffle, copy, save and read more](docs/window.png)

- 1,128 texts: 800 Quran passages and 328 ahadith, tagged by mood and occasion (Jumu'ah,
  Ayyam al-Bid, Ramadan, the last ten nights, both Eids, Arafah, Muharram, Ashura and more).
  It remembers what it has shown, so you see new ones before repeats
- The photo answers your mood: soft pastel light for anxious, warm sun for sad, glowing evenings for
  lonely, open roads for unmotivated. Tender moods also get a softer, warmer finish
- The text is light on dark photos and dark on bright ones. Noor measures the photo behind the words and
  picks the colour that lets the photo stay closest to how it was taken
- In Bangla there are 839 of these texts: 633 passages and 206 ahadith, from published translations, word for word
- Next prayer time, sehri and iftar, and days to Ramadan in the widget on Windows and Android, worked out on your own device
- Arabic is pulled from a verified Uthmani text by reference, never typed by hand
- No tray icon, no sound

## Install
Download the file for your system from the
[latest release](https://github.com/sadmansaq1b/noor-al-qalb/releases/latest). None of them need
Python, and there is nothing more to download: over 500 photos and a set of quiet wallpapers made for Noor are
inside. The Android app has about 200 of them, so it stays small.

| System | File |
|---|---|
| Windows 10 and 11 | `NoorAlQalb-Setup-<version>.exe` |
| Mac with an M chip | `NoorAlQalb-<version>-apple-silicon.dmg` |
| Mac with an Intel chip | `NoorAlQalb-<version>-intel.dmg` |
| Ubuntu, Debian, Mint | `noor-al-qalb_<version>_amd64.deb` |
| Other Linux | `NoorAlQalb-<version>-x86_64.AppImage` |
| Android 8 and newer | `NoorAlQalb-<version>-android-test.apk` |

The Mac, Linux and Android versions are new and have only been tested on GitHub's build machines. If something
looks wrong on yours, please [open an issue](https://github.com/sadmansaq1b/noor-al-qalb/issues).

**Windows.** Open the file and click through. No admin rights needed. If C: is nearly full, choose a folder on
another drive: Noor then keeps its own files there too. The installer isn't signed, so
Windows may say "Windows protected your PC": choose **More info**, then **Run anyway**.
Coming from the `install.bat` version? Run its `uninstall.bat` first.

**Mac.** Open the file and drag Noor al-Qalb to Applications, then open it from there. The app isn't
signed by Apple, so the first time macOS blocks it: go to System Settings, Privacy & Security, scroll
down and choose **Open Anyway**.

**Linux.** Install the `.deb` with `sudo apt install ./noor-al-qalb_<version>_amd64.deb`, or make the
AppImage executable and open it (some systems need `libfuse2` for AppImages). It knows GNOME, KDE Plasma,
XFCE, Cinnamon, MATE, LXQt, LXDE and sway, and uses `feh` elsewhere.

**Android.** This is still a test version. Its signing key is temporary, so before installing a later version you
will have to uninstall this one, which removes your settings and added photos.
Open the file on your phone and allow your browser to install apps when it asks. Pick a mood
to set your first wallpaper. From then on a new one comes every day, soon after midnight or when you next
use the phone. Each day shows one short text, an ayah one day and a hadith the next, with the translation in
large letters and the Arabic smaller above it, on the lock screen, with the photo alone behind your icons. Under Settings you can choose only ayat, only hadith or
both together, allow long texts, and set the Hijri date. Your own
photos go in under Photos: the app keeps a copy, and can use only yours, only its own, your favourites or one
category. Under Widget
is a home screen widget with the time, the date, the Hijri date, the next prayer, sehri and iftar, the days to
Ramadan and the weather, each of which you can turn on or off. The internet is only used to find your city and, with Weather on,
for its weather about once an hour, both from [Open-Meteo.com](https://open-meteo.com). If
wallpapers stop changing, turn off battery saving for Noor al-Qalb in the phone's settings: some brands
stop apps in the background.

On Pixels and some other phones, a very large two-line clock covers the ayah when there are no notifications.
Turn it off in the phone's lock screen settings (on a Pixel: Settings, Display, Lock screen, "Dynamic clock";
the name differs between versions).

On Mac and Linux, open the app once: from then on it starts by itself when you log in.

- **Update:** install the newer version over the old one, then on Mac and Linux open it once. Your
  settings, history and own photos are kept.
- **Update on Android:** uninstall the test version first. Uninstalling the app removes its data.

## Uninstall
In the Noor window: **Settings**, **Uninstall Noor**. It stops the app, removes it and asks whether to keep your
photos and settings. Or without opening the window:

- **Windows:** Start menu, Noor al-Qalb, **Uninstall Noor al-Qalb**. It is also in Windows Settings under Apps
- **Mac:** `"/Applications/Noor al-Qalb.app/Contents/MacOS/NoorWallpaper" -uninstall` in Terminal
- **Linux:** `sudo apt remove noor-al-qalb`, or run the AppImage with `-uninstall`
- **Android:** hold the app's icon and choose Uninstall. This also removes its data

## Using it
**Set Mood** opens the Noor window. Every change shows on the wallpaper straight away.

- **Today:** click a mood, or **Shuffle** for another text. **New photo** changes only the photo. **Copy text**
  copies the words with their reference, **Save image** keeps the wallpaper in the `saved` folder, and
  **Read more** opens the text on its source site, with explanation. The mood clears each morning
- **Photos:** look through all of them or one category: mosques, sky, sea, lakes, mountains, forest, desert, fields,
  flowers, paths, mist or night. Click the heart on a photo to keep it in your favourites. **Use these every day** takes
  your daily wallpaper from what is listed, such as only your favourites or only the sea. Add your own photos here too,
  and keep one for a certain mood
- **Widget** (Windows): the time, the date, the Hijri date, the next prayer, sehri and iftar, the days to Ramadan and the weather
  on your desktop, behind your windows. Turn each part on or off, choose its look, and drag it where you like.
  The internet is only used to find your city and, with Weather on, for its weather about once an hour, both from
  [Open-Meteo.com](https://open-meteo.com). The widget adds about 20 MB of RAM while it is on
- **Settings:** each day shows a short ayah and a hadith. You can choose only ayat, only hadith or one of them each
  day by turns, allow long texts, move the text to the other side, and set
  today's Hijri date. **Language** changes the wallpaper to Bangla; the window itself stays in English.
  **Light follows the day** makes the photo cooler at dawn, warmer at sunset and darker at night

## Prayer times
Noor works them out from the position of your city. Choose how Fajr and Isha are found (Karachi, Muslim World
League, Umm al-Qura, ISNA or Egypt) and whether Asr is Hanafi or standard. They can differ from your mosque's
timetable by a few minutes, and many timetables add a margin for safety, so follow your mosque where they differ.

**Sehri and iftar** can show in Ramadan only, from the night before it to the last iftar, or every day for other fasts.
They are off until you turn them on. For safety sehri ends 3 minutes before Fajr begins, and iftar is 3 minutes after
sunset. Follow your local timetable where it differs.

## Your own backgrounds
The `backgrounds` folder, `config.json` and `saved` are in your Noor al-Qalb folder:
- **Windows:** open **My photos and settings** from the Start menu, under Noor al-Qalb
  (`%LOCALAPPDATA%\NoorWallpaper`, or `data` in the app's folder if you installed it on another drive)
- **Mac:** `~/Library/Application Support/NoorWallpaper`
- **Linux:** `~/.local/share/NoorWallpaper`

When running from source they are in the repo folder.

The easiest way is **Photos**, **Add photos** in the Noor window. You can also put `.jpg`, `.png` or `.webp`
photos in the `backgrounds` folder yourself. The engine picks one photo
per day and avoids recent ones. It darkens the text side as much as each photo needs, so the text
stays readable. The installed app mixes them with the photos it comes with. From source, Noor
uses its own [wallpapers](wallpapers/README.md) until you add some.

For photos that match a mood, put them in a subfolder with the mood's name, for example
`backgrounds\anxious`.

The repo has Noor's own wallpapers but no photos. From source, double-click **`get_backgrounds.bat`** to download
over 500 public-domain photos, sorted by mood, from Wikimedia Commons (about 300 MB) and
18 mosque photos from Pexels (about 11 MB). It opens one Unsplash photo in your browser so you can save it by hand.
Credits are in [backgrounds/README.md](backgrounds/README.md).

## Settings (`config.json`)
Most of these are in the window under Settings.

| key | default | meaning |
|---|---|---|
| `show` | `"both"` | An ayah and a hadith. `"turns"` is an ayah one day and a hadith the next. Or `"ayah"`, `"hadith"` |
| `language` | `"en"` | `"bn"` for Bangla. Only texts with a published Bangla translation are shown |
| `hadith_arabic` | `true` | Show the Arabic of a hadith that is alone on the wallpaper |
| `hadith_grade` | `false` | Show how authentic a hadith is, such as sahih, below its reference |
| `light_follows_day` | `false` | Cooler at dawn, warmer at sunset, darker at night |
| `long_texts` | `false` | `true` also uses the long texts, in smaller letters |
| `photos` | `"both"` | `"mine"` uses only your photos, `"noor"` only the ones it came with, `"favourites"` the ones with a heart, and `"kind:sea"` one category |
| `favourites` | `[]` | The photos with a heart |
| `hijri_offset` | `-1` | Days added to the Umm al-Qura date. `-1` matches Bangladesh moon sighting. Use `0` for Saudi dates. |
| `text_side` | `"right"` | `"right"` or `"left"` |
| `backgrounds_dir` | `"backgrounds"` | Folder with your photos |
| `check_interval_minutes` | `10` | How often the engine checks for a mood change (the date is checked every minute) |
| `mood_resets_daily` | `true` | Clear the mood each new day |
| `photo_follows_mood` | `true` | Use the photos in `backgrounds\<mood>` for that mood |
| `soften_photos` | `true` | Soften and tint the photo to suit the mood. `false` shows photos as they are |
| `widget` | off | The desktop widget, set on the Widget page (Windows only) |
| `start_at_login` | `true` | Mac and Linux only. After changing it, open the app once |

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
For developers. On Windows, clone the repo into a permanent folder,
install Python 3.10+ (tick "Add python.exe to PATH") and double-click `install.bat`. It installs the
libraries, adds the engine to Startup and puts **Set Mood** on your Desktop. `uninstall.bat` undoes
that. On Mac and Linux, run `pip install -r requirements.txt`, then `python mood.pyw` for the window or
`python engine.py -run` for the engine (Python needs Tk: `python3-tk` on Debian and Ubuntu).

```
python engine.py -preview 2026-11-27 anxious   # writes previews/preview_2026-11-27_anxious.png
python engine.py -once                         # render and set today's wallpaper now
```
Rendered wallpapers (the last 3 are kept) and `engine.log` are in the Noor al-Qalb folder listed above.
`state.json` (current mood, shuffle and what was shown before) is in the repo folder.

To build an installer yourself, see the top of [tools/build_app.py](tools/build_app.py). For the Android app
see [tools/build_android_assets.py](tools/build_android_assets.py).

## Contributing
Pull requests are welcome, especially corrections to hadith references and English meanings.
Read [CONTRIBUTING.md](CONTRIBUTING.md) first. CI checks the Arabic against
`quran.json`, and that every text renders and fits.

Questions and ideas go in [Discussions](https://github.com/sadmansaq1b/noor-al-qalb/discussions).
Everyone taking part follows the [Code of Conduct](CODE_OF_CONDUCT.md). Report security problems
privately, as described in [SECURITY.md](SECURITY.md).

## Licence
An open-source project by SiF8 Labs.

Copyright © 2026 Sadman Saqib Sifat.

Licensed under the GNU General Public License v3.0.

Official website: [sif8.com](https://sif8.com)

Code: [GPL-3.0](LICENSE). The name and logo are not part of that licence. Quran text and content: CC BY-SA 4.0, from
[risan/quran-json](https://github.com/risan/quran-json) (Arabic text via quranenc.com).
Large library: unmodified texts from
[QuranEnc.com](https://quranenc.com) (Rowwad Translation Center, Saheeh International) and
[HadeethEnc.com](https://hadeethenc.com), under those sites' terms. Fonts: SIL OFL 1.1. Details in [NOTICE.md](NOTICE.md).
