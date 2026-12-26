"""Drive the built app and check it behaves: python packaging/smoke.py PATH_TO_APP [SCREENSHOT_FOLDER]

Checks one render, one engine at a time, stopping it, the widget on Windows, and that the window opens. Without
NOOR_DRY_RUN=1 it also changes the wallpaper and, on macOS and Linux, checks starting at login.
Uses a throwaway data folder.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

exe = str(Path(sys.argv[1]).resolve())
shots = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else None
data = Path(tempfile.mkdtemp(prefix="noor-smoke-")) / "data نور"
env = dict(os.environ, NOOR_DATA=str(data))
dry = bool(env.get("NOOR_DRY_RUN"))
failed = []


def check(what, ok, more=""):
    print(("ok    " if ok else "FAIL  ") + what, more, flush=True)
    if not ok:
        failed.append(what)


def wait_for(cond, seconds=40):
    end = time.time() + seconds
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.2)
    return False


def log():
    f = data / "engine.log"
    return f.read_text(encoding="utf-8") if f.exists() else ""


def shoot(name):
    if not shots:
        return
    shots.mkdir(parents=True, exist_ok=True)
    cmd = {"darwin": ["screencapture", "-x"], "linux": ["import", "-window", "root"]}.get(sys.platform)
    if sys.platform == "win32":
        from PIL import ImageGrab
        if name != "window":  # the build's own console lies over the desktop
            subprocess.run(["powershell", "-NoProfile", "-Command", "(New-Object -ComObject Shell.Application).MinimizeAll()"], timeout=30)
            time.sleep(1.5)
        ImageGrab.grab().save(shots / f"{name}.png")
    if cmd:
        subprocess.run([*cmd, str(shots / f"{name}.png")], timeout=30)


widget = sys.platform == "win32"
if widget:
    data.mkdir(parents=True)
    (data / "config.json").write_text(json.dumps({"widget": {
        "on": True, "prayer": True, "ramadan": True, "fasting": "always", "dhikr": True, "slots": {"dhikr": "tl", "clock": "bl"},
        "city": {"name": "Dhaka", "place": "Dhaka", "lat": 23.71, "lon": 90.41}}}), encoding="utf-8")

try:
    r = subprocess.run([exe, "-once"], env=env, timeout=90)
    check("renders once", r.returncode == 0 and any(data.glob("wallpaper_*.png")), log()[-300:])
    time.sleep(3)
    shoot("wallpaper")

    engine = subprocess.Popen([exe, "-run"], env=env)
    check("engine starts", wait_for(lambda: " started (pid" in log()))
    second = subprocess.run([exe, "-run"], env=env, timeout=40)
    check("a second engine leaves", second.returncode == 0 and engine.poll() is None)
    if widget:
        check("the engine starts the widget", wait_for(lambda: "widget started" in log()))
        time.sleep(4)
        import ctypes
        user = ctypes.windll.user32
        user.SetProcessDPIAware()
        at = round(72 * user.GetSystemMetrics(1) / 1080)  # on the first letters of the dhikr counter
        user.SetCursorPos(at, at)
        user.mouse_event(2, 0, 0, 0, 0)
        user.mouse_event(4, 0, 0, 0, 0)
        counted = data / "dhikr.json"
        ok = wait_for(counted.exists, 5)
        shoot("widgets")
        if os.environ.get("GITHUB_ACTIONS"):  # elsewhere a window may be in front of it
            check("a click counts one dhikr", ok and json.loads(counted.read_text(encoding="utf-8"))["count"] == 1)
    r = subprocess.run([exe, "-stop"], env=env, timeout=40)
    if widget:
        check("the widget stops with it", wait_for(lambda: "widget stopped" in log(), 10))
    check("engine stops when asked", r.returncode == 0 and wait_for(lambda: engine.poll() is not None, 5))

    window = subprocess.Popen([exe], env=env)
    time.sleep(6)
    check("window stays open", window.poll() is None)
    shoot("window")
    if not dry and sys.platform != "win32":
        check("window started the engine", wait_for(lambda: log().count(" started (pid") == 2))
        entry = (Path.home() / "Library/LaunchAgents/io.github.sadmansaq1b.noorwallpaper.plist"
                 if sys.platform == "darwin" else Path.home() / ".config/autostart/noor-al-qalb.desktop")
        check("starts at login", entry.exists(), entry.read_text() if entry.exists() else "")
    window.kill()
    window.wait()
    state = json.loads((data / "state.json").read_text(encoding="utf-8"))
    check("remembers what it showed", len(state.get("history", [])) == 1)
    check("nothing went wrong in the log", "Traceback" not in log())
finally:
    subprocess.run([exe, "-stop"], env=env, timeout=40)
    print(log())
sys.exit(1 if failed else 0)
