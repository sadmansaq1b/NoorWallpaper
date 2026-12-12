# Noor Wallpaper — build brief for Claude Code

Paste this whole file to Claude Code, opened in this folder.

## Goal
A lightweight Windows wallpaper engine for me (Sifat). Every day it sets a new
wallpaper with one Quran ayah (Arabic + English meaning) and one hadith
(English + reference). Picks depend on the Hijri date and on my mood.
Windows only. English only. No admin rights needed.

## What already exists (done and tested; don't rewrite it)
- `content.json`: 61 ayat + 49 hadith, tagged by mood and occasion.
  The Arabic is pulled from a verified Uthmani Quran text (`quran.json`) by
  `build_content.py`. **Never edit the Arabic by hand.** To add an ayah,
  add it to `build_content.py` and re-run it.
- `wallpaper_core.py`: platform-independent core.
  - `to_hijri()` uses Umm al-Qura via `hijridate`, plus an offset (default **-1**
    for Bangladesh moon sighting)
  - `occasions_for()` covers Friday, Mon/Thu, Ayyam al-Bid, Ramadan, the last ten
    nights, Eid al-Fitr, Shawwal, the first ten days of Dhul Hijjah, Arafah,
    Eid al-Adha, Muharram, Ashura, Rajab, Sha'ban, and the sacred months
  - `select()` picks content: ayah = strong occasion > mood > weak occasion > general;
    hadith = mood > occasion > general. It's deterministic per day, and the
    `shuffle` int re-rolls.
  - `render_wallpaper(day, mood, size, hijri_offset, shuffle, background, text_side)`
    returns a PIL image.
  - Arabic is shaped with **uharfbuzz** and rasterised with **freetype-py**
    (Amiri Quran font). This is deliberate: Pillow's own Arabic support depends
    on raqm/fribidi, which is often missing on Windows. Keep this path.
- `fonts/`: AmiriQuran, Amiri, Cormorant Garamond, and Inter (all OFL).
- `preview_*.png`: approved look.

Run `python wallpaper_core.py 2026-11-27 anxious` to render a test preview.

## What to build
1. **`requirements.txt`**: pillow, hijridate, uharfbuzz, freetype-py.
2. **`config.json`** (create with defaults if missing):
   `hijri_offset: -1`, `text_side: "right"`, `backgrounds_dir: "backgrounds"`,
   `check_interval_minutes: 10`, `mood_resets_daily: true`.
3. **`engine.py`** (runs with `pythonw`, no console window):
   - Gets the primary screen resolution through ctypes (call
     `SetProcessDpiAwareness(2)` first so 4K and scaled displays get full resolution).
   - Background choice: if `backgrounds/` has jpg/png/webp, pick one per day
     (seeded by the date, avoiding yesterday's); otherwise use the generated background.
   - Renders to `%LOCALAPPDATA%\NoorWallpaper\wallpaper_YYYY-MM-DD.png`
     (keep only the last 3 files), then sets it with
     `SystemParametersInfoW(SPI_SETDESKWALLPAPER=20, 0, path, 3)`. Also set the
     registry `WallpaperStyle=10` (fill) so Windows doesn't stretch it.
   - Loop: every N minutes, check whether the date or mood changed and re-render
     if so. This handles sleep and wake past midnight. Use a lock file so only
     one instance runs at a time.
   - State lives in `state.json`: `{mood, mood_date, shuffle, last_rendered}`.
     If `mood_resets_daily` is true and `mood_date != today`, clear the mood
     (mood resets every morning).
   - Logs to `engine.log` (rotating, small).
   - CLI flags: `--once` (render, set, exit), `--preview DATE MOOD`.
4. **`mood.pyw`**: a small, good-looking tkinter window, dark themed to match the
   wallpaper, about 420×520 px, centred.
   - Buttons for: anxious, sad, angry, lonely, unmotivated, overwhelmed,
     rizq (label it "worried about rizq"), grateful, hopeful, driven, plus
     "No mood".
   - A "Shuffle today's picks" button that increments `shuffle`.
   - On click: write `state.json`, run the render once immediately
     (import the engine and call it in-process; no waiting for the loop), then close.
5. **`install.bat`** (no admin):
   - Check that Python 3.10+ is installed; if not, print the python.org link and stop.
   - `pip install -r requirements.txt` (user site is fine).
   - Create a Startup shortcut (`shell:startup`) running `pythonw engine.py`,
     and a Desktop shortcut "Set Mood" running `pythonw mood.pyw`.
     PowerShell WScript.Shell is fine for creating the shortcuts.
   - Start the engine immediately.
6. **`uninstall.bat`**: removes both shortcuts and stops the engine.
   It doesn't delete my files.
7. **`README.md`**: short. Covers installing, adding my own backgrounds,
   changing the Hijri offset, and adding content.

## Testing on this PC (do all of these)
- Render previews for: today; a Friday with mood "anxious"; 13 Jumada al-Akhirah
  1448; 1 Shawwal 1448 (~10 Mar 2027); 9 Dhul Hijjah 1448 (~16 May 2027).
  Open each image and check that the Arabic joins correctly, nothing overflows,
  and ﷺ shows in gold.
- Run `install.bat`, confirm the wallpaper actually changes, open Set Mood, pick
  a mood, and confirm the wallpaper updates within a couple of seconds.
- Check that idle CPU stays near 0% and RAM stays small.
- Test with one of my own photos in `backgrounds/`.

## Rules
- Don't change the Arabic in `content.json` by hand.
- No music or audio, ever.
- Keep it light: no tray icon libraries or heavy frameworks unless I ask.
- Hadith references follow common sunnah.com numbering. Don't "correct" them
  without telling me first.
