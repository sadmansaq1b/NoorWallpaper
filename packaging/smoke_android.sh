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
# tap the middle of the view with this text
tap() {
  adb shell uiautomator dump /data/local/tmp/ui.xml >/dev/null 2>&1
  local b; b=$(adb exec-out cat /data/local/tmp/ui.xml | tr '>' '\n' | grep -F "text=\"$1\"" | grep -oE '\[[0-9]+,[0-9]+\]\[[0-9]+,[0-9]+\]' | head -1 | tr -c '0-9\n' ' ')
  [ -z "$b" ] && { fail "no \"$1\" on the screen"; return 1; }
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
tap "Shuffle today's picks"
until_state '"shuffle":1.*"last_rendered":"[^"]*\|1\||"last_rendered":"[^"]*\|1\|.*"shuffle":1' && [ "$first" != "$(state | grep -oE '"current":\[[^]]*\]')" ] && ok "shuffle gives other texts" || fail "shuffle: $(state)"
sleep 3; tap "Copy text"; sleep 1; shot 3-copied
adb shell input keyevent HOME; sleep 3; shot 4-home
adb shell locksettings set-disabled false >/dev/null 2>&1
adb shell settings put secure lock_screen_lock_after_timeout 0
adb shell input keyevent SLEEP; sleep 8; adb shell input keyevent WAKEUP; sleep 3; shot 5-lock
adb shell wm dismiss-keyguard; sleep 1
adb shell am start -W -n $app/.MainActivity >/dev/null; sleep 2
tap "Lock screen" && sleep 1 && shot 6-choice && tap "Lock and home screen"
until_state '"where":"both".*"last_rendered":"[^"]*both"|"last_rendered":"[^"]*both".*"where":"both"' && ok "the text can go on both screens" || fail "where: $(state)"
sleep 3; adb shell input keyevent HOME; sleep 3; shot 7-both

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
