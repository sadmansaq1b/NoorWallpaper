#!/bin/bash
# Run inside a virtual screen and its own D-Bus session (see .github/workflows/installers.yml).
set -eu
export XDG_CURRENT_DESKTOP=XFCE
xfconf-query -c xfce4-desktop -l >/dev/null 2>&1 || true
xfwm4 & xfdesktop &
sleep 4
python packaging/smoke.py /usr/bin/noor-al-qalb shots

# a real click on one of the moods
export NOOR_DATA=/tmp/noor-click
noor-al-qalb & sleep 7
WIDTH=0
for id in $(xdotool search --onlyvisible --name 'Noor al-Qalb'); do  # there is more than one with this name
  eval "$(xdotool getwindowgeometry --shell "$id")"
  echo "window $id at $X,$Y size ${WIDTH}x$HEIGHT"
  [ "$WIDTH" -ge 900 ] && [ "$HEIGHT" -ge 550 ] && break
done
xdotool mousemove --window "$id" $((WIDTH * 30 / 100)) $((HEIGHT * 68 / 100)) sleep 0.3 click 1
sleep 9
import -window root shots/after-click.png
grep '"mood": "[a-z]' "$NOOR_DATA/state.json"  # stops here if the click did nothing
echo "ok    clicking a mood sets it"
noor-al-qalb -stop

# GNOME keeps its wallpaper in gsettings, which can be checked without running GNOME
export XDG_CURRENT_DESKTOP=ubuntu:GNOME NOOR_DATA=/tmp/noor-gnome APPIMAGE_EXTRACT_AND_RUN=1
chmod +x dist/*.AppImage
dist/*.AppImage -once
gsettings get org.gnome.desktop.background picture-uri | tee /dev/stderr | grep -q 'noor-gnome/wallpaper_'
echo "ok    AppImage sets the GNOME wallpaper"
cp dist/*.AppImage /tmp/noor.AppImage
/tmp/noor.AppImage -uninstall -all
[ ! -e /tmp/noor.AppImage ] && [ ! -e "$NOOR_DATA" ]
echo "ok    AppImage uninstalls"
