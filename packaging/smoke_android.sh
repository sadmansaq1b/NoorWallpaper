#!/bin/bash
# Drive the app on a running emulator: bash packaging/smoke_android.sh APK_FOLDER SCREENSHOT_FOLDER
set -u
apks=$1; shots=$2; mkdir -p "$shots"
app=io.github.sadmansaq1b.noorwallpaper
bad=0
ok() { echo "ok    $1"; }
fail() { echo "FAIL  $1"; bad=1; }
state() { adb shell run-as $app cat files/state.json 2>/dev/null; }
shot() { adb exec-out screencap -p > "$shots/$1.png"; }
# wait until the state matches, at most 40 seconds
until_state() { for _ in $(seq 40); do state | grep -qE "$1" && return 0; sleep 1; done; return 1; }
# tap the middle of the view with this text or description; try_tap doesn't mind if it isn't there
tap() { try_tap "$1" || { fail "no \"$1\" on the screen"; return 1; }; }
try_tap() {
  adb shell uiautomator dump /data/local/tmp/ui.xml >/dev/null 2>&1
  local b; b=$(adb exec-out cat /data/local/tmp/ui.xml | tr '>' '\n' | grep -iE "(text|content-desc)=\"($1)\"" | grep -oE '\[[0-9]+,[0-9]+\]\[[0-9]+,[0-9]+\]' | head -1 | tr -c '0-9\n' ' ')
  [ -z "$b" ] && return 1
  set -- $b; adb shell input tap $((($1 + $3) / 2)) $((($2 + $4) / 2))
}

adb logcat -c
adb install -r -g "$apks/app-debug.apk" >/dev/null && ok "installs" || fail "installs"
adb install -r "$apks/app-debug-androidTest.apk" >/dev/null
out=$(adb shell am instrument -w $app.test/$app.SelfTest); echo "$out"
echo "$out" | grep -q "ALL GOOD" || fail "self test"
adb pull -q "/sdcard/Android/data/$app/files/samples" "$shots/" >/dev/null 2>&1 || adb pull "/sdcard/Android/data/$app/files/samples" "$shots/" >/dev/null || fail "samples"

adb shell am start -W -n $app/.MainActivity | grep -E "TotalTime"
sleep 3; shot 1-first-open
state | grep -q last_rendered && fail "changed the wallpaper before being asked" || ok "opening it changes nothing"
tap "Lonely"
until_state '"mood":"lonely".*"daily":true|"daily":true.*"mood":"lonely"' && ok "a mood sets the wallpaper and turns on daily" || fail "mood: $(state)"
sleep 4; shot 2-after-mood
first=$(state | grep -oE '"current":\[[^]]*\]')
tap "Shuffle"
until_state '"shuffle":1.*"last_rendered":"[^"]*\|1\||"last_rendered":"[^"]*\|1\|.*"shuffle":1' && [ "$first" != "$(state | grep -oE '"current":\[[^]]*\]')" ] && ok "shuffle gives other texts" || fail "shuffle: $(state)"
sleep 3; tap "Copy text"; sleep 1; shot 3-copied
adb shell input keyevent HOME; sleep 3; shot 4-home
adb shell locksettings set-disabled false >/dev/null 2>&1
adb shell settings put secure lock_screen_lock_after_timeout 0
adb shell input keyevent SLEEP; sleep 8; adb shell input keyevent WAKEUP; sleep 3; shot 5-lock
adb shell wm dismiss-keyguard; sleep 1
adb shell am start -W -n $app/.MainActivity >/dev/null; sleep 2
tap "Settings"; sleep 1; shot 6-settings
tap "Each day"; sleep 1; shot 6-each-day; tap "One ayah"
until_state '"last_rendered":"[^"]*\|ayah\|short\|lock"' && state | grep -qE '"current":\["[^",]*"\]' && ok "one ayah a day" || fail "one ayah: $(state)"
sleep 4
tap "Lock screen" && sleep 1 && shot 6-choice && tap "Lock and home screen"
until_state '"where":"both".*"last_rendered":"[^"]*both"|"last_rendered":"[^"]*both".*"where":"both"' && ok "the text can go on both screens" || fail "where: $(state)"
sleep 3
tap "Language" && sleep 1 && tap "বাংলা"
until_state '"language":"bn".*"last_rendered":"[^"]*\|bn\||"last_rendered":"[^"]*\|bn\|.*"language":"bn"' && ok "Bangla" || fail "Bangla: $(state)"
sleep 3; adb shell input keyevent HOME; sleep 3; shot 7-both

# your own photo, through the phone's own picker
adb push -q "$(find "$shots/samples" -name home.jpg | head -1)" /sdcard/Pictures/noor-test.jpg >/dev/null
adb shell am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d file:///sdcard/Pictures/noor-test.jpg >/dev/null
adb shell content call --uri content://media --method scan_volume --arg external_primary >/dev/null 2>&1
adb shell am start -W -n $app/.MainActivity >/dev/null; sleep 2
tap "Photos"; sleep 3; shot 10-photos
tap "Add to favourites"; until_state '"favourites":\["' && ok "a heart keeps a photo" || fail "favourites: $(state)"
tap "Favourites"; sleep 2; shot 10-photos-favourites
tap "All"; sleep 1
for _ in 1 2 3; do adb shell input swipe 500 1800 500 400 200; done; sleep 2; shot 10-photos-further
tap "Today"; sleep 1; tap "Photos"; sleep 2
tap "Add photos"; sleep 5; shot 11-picker
try_tap "noor-test.jpg" || try_tap "(Photo|Media) taken on.*" || fail "no photo in the picker"
sleep 2; shot 12-picked
try_tap "Add( \(1\))?|Done|Open|Select"; sleep 6
adb shell run-as $app ls files/photos/any 2>/dev/null | grep -q jpg && ok "a photo can be added" || fail "no photo was added"
shot 13-photos
tap "Your photo" && sleep 1 && shot 14-photo-menu && tap "Use it now"
until_state '"last_rendered":"[^"]*my:' && ok "it can be used at once" || fail "photo: $(state)"
sleep 4

# the widget, with real weather
look() { adb shell run-as $app cat shared_prefs/widget.xml 2>/dev/null; }
tap "Widget"; sleep 2; shot 15-widget
look | grep -q 'name="now"' && fail "asked for weather before a city was chosen"
tap "Weather"; sleep 2; adb shell input text Dhaka; sleep 1; shot 16-city
tap "Search"; sleep 6; shot 17-cities
tap "Dhaka, .*Bangladesh"; sleep 6
look | grep -q 'name="now"' && ok "weather for a chosen city" || fail "weather: $(look)"
tap "Next prayer"; sleep 1; look | grep -q 'name="prayer" value="true"' && ok "the next prayer" || fail "prayer: $(look)"
tap "Sehri and iftar"; sleep 1; tap "Every day"; sleep 1; look | grep -q '"fasting">always' && ok "sehri and iftar" || fail "fasting: $(look)"
shot 17-prayer; adb shell input swipe 500 1800 500 1200 400; sleep 2; tap "Days to Ramadan"; sleep 1
adb shell input swipe 500 1800 500 300 300; sleep 1; adb shell input swipe 500 1800 500 300 300; sleep 2; shot 17-widget-options
tap "Gold"; tap "Clear"; sleep 1; look | grep -q '"colour">gold' && ok "its look can be changed" || fail "look: $(look)"
adb shell input swipe 500 600 500 1900 200; sleep 1; adb shell input swipe 500 600 500 1900 200; sleep 4; shot 18-widget-styled
adb shell input swipe 500 1800 500 300 300; sleep 1; adb shell input swipe 500 1800 500 300 300; sleep 2
tap "Glass"; tap "Cream"; sleep 1
adb shell input swipe 500 700 500 1900 200; sleep 1; adb shell input swipe 500 700 500 1900 200; sleep 1
tap "Add to home screen"; sleep 3; shot 19-pin
try_tap "Add automatically" || try_tap "Add to home screen" || try_tap "Add" || fail "the phone didn't offer to add it"
sleep 4; adb shell input keyevent HOME; sleep 3; shot 20-home-widget
adb shell dumpsys appwidget | grep -A3 "^Widgets:" -A40 | grep -q "ClockWidget" && ok "the widget is on the home screen" || fail "no widget"
adb shell dumpsys jobscheduler | grep -c "$app/.DailyJob"
adb shell am start -W -n $app/.MainActivity >/dev/null; sleep 2; tap "Today"; sleep 2; shot 21-today

adb shell dumpsys jobscheduler | grep -q "$app/.DailyJob" && ok "the daily check is scheduled" || fail "no daily job"
adb shell dumpsys alarm | grep -q "$app/.Wake" && ok "the midnight alarm is set" || fail "no alarm"
# the next day: the mood clears and there is a new wallpaper, without opening the app
adb root >/dev/null; sleep 3; adb wait-for-device
adb shell settings put global auto_time 0
adb shell am force-stop com.android.settings
tomorrow=$(adb shell date -d "@$(($(adb shell date +%s | tr -d '\r') + 86400))" +%Y-%m-%d | tr -d '\r')
adb shell date "$(date -d "$tomorrow 09:00" +%m%d%H%M%Y.%S)" >/dev/null
adb shell am broadcast -a android.intent.action.TIME_SET -n $app/.Wake >/dev/null
until_state "\"last_rendered\":\"$tomorrow\\|-\\|0" && ok "a new day brings a new wallpaper" || fail "new day $tomorrow: $(state)"
adb shell input keyevent HOME; sleep 3; shot 8-next-day

adb install -r "$apks/app-release.apk" >/dev/null && adb shell am start -W -n $app/.MainActivity | grep -q "Status: ok" && ok "the release build opens" || fail "release build"
sleep 3; shot 9-release
adb logcat -d -s Noor:V AndroidRuntime:E | tail -40
adb logcat -d | grep -A12 "FATAL EXCEPTION" | grep -q "$app" && fail "it crashed"
exit $bad
