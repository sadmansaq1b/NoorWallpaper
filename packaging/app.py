"""Entry point of the installed app, NoorWallpaper.exe on Windows.

    NoorWallpaper.exe          the Set Mood window
    NoorWallpaper.exe -run     the background engine (started at sign-in)
    NoorWallpaper.exe -once / -stop / -preview DATE MOOD   as in engine.py
"""
import sys

import engine

if len(sys.argv) > 1:
    sys.exit(engine.main(sys.argv[1:]))

import mood_window

mood_window.main()
