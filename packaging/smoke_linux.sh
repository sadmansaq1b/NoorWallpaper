#!/bin/bash
# Run inside a virtual screen and its own D-Bus session (see .github/workflows/installers.yml).
set -eu
export XDG_CURRENT_DESKTOP=XFCE
xfconf-query -c xfce4-desktop -l >/dev/null 2>&1 || true
xfwm4 & xfdesktop &
sleep 4
python packaging/smoke.py /usr/bin/noor-wallpaper shots

# a real click on one of the moods
export NOOR_DATA=/tmp/noor-click
noor-wallpaper & sleep 7
id=$(xdotool search --name 'Set Mood' | tail -1)
eval "$(xdotool getwindowgeometry --shell "$id")"
xdotool mousemove $((X + WIDTH * 28 / 100)) $((Y + HEIGHT * 26 / 100)) click 1
sleep 9
import -window root shots/after-click.png
grep '"mood": "[a-z]' "$NOOR_DATA/state.json"  # stops here if the click did nothing
echo "ok    clicking a mood sets it"
noor-wallpaper -stop

# GNOME keeps its wallpaper in gsettings, which can be checked without running GNOME
export XDG_CURRENT_DESKTOP=ubuntu:GNOME NOOR_DATA=/tmp/noor-gnome APPIMAGE_EXTRACT_AND_RUN=1
chmod +x dist/*.AppImage
dist/*.AppImage -once
gsettings get org.gnome.desktop.background picture-uri | tee /dev/stderr | grep -q 'noor-gnome/wallpaper_'
echo "ok    AppImage sets the GNOME wallpaper"
