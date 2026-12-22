"""Windows, on a build machine only: install on another drive, check where the files go, then uninstall."""
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

if not os.environ.get("GITHUB_ACTIONS"):
    sys.exit("This installs and removes Noor al-Qalb. It is meant for GitHub's machines.")
setup = next(Path("dist").glob("NoorAlQalb-Setup-*.exe"))
subprocess.run(["subst", "N:", tempfile.mkdtemp()], check=True)  # stands in for a second drive
app, old = Path("N:/Noor"), Path(os.environ["LOCALAPPDATA"]) / "NoorWallpaper"
links = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs"
old.mkdir(exist_ok=True)
(old / "config.json").write_text('{"text_side": "left"}', encoding="utf-8")
failed = 0


def check(what, cond):
    global failed
    end = time.time() + 40
    while not (ok := cond()) and time.time() < end:
        time.sleep(0.3)
    print("ok   " if ok else "FAIL ", what, flush=True)
    failed += not ok


subprocess.run([str(setup), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/DIR=N:\\Noor", "/TASKS=startup"], check=True, timeout=120)
check("installs on another drive", (app / "NoorWallpaper.exe").exists)
check("draws there", lambda: any((app / "data").glob("wallpaper_*.png")))
check("brought the settings along", lambda: json.loads((app / "data/config.json").read_text("utf-8"))["text_side"] == "left")
check("draws nothing on C:", lambda: not any(old.glob("wallpaper_*.png")))
check("starts with Windows", (links / "Startup/Noor al-Qalb.lnk").exists)
check("uninstaller in the Start menu", (links / "Noor al-Qalb/Uninstall Noor al-Qalb.lnk").exists)
window = subprocess.Popen([str(app / "NoorWallpaper.exe")])
time.sleep(6)
subprocess.run([str(app / "unins000.exe"), "/VERYSILENT", "/SUPPRESSMSGBOXES"], check=True, timeout=120)
check("uninstalls, with the window open", lambda: not (app / "NoorWallpaper.exe").exists() and not (app / "_internal").exists())
check("closed the window", lambda: window.poll() is not None)
check("no longer starts with Windows", lambda: not (links / "Startup/Noor al-Qalb.lnk").exists())
check("keeps the user's files", (app / "data/config.json").exists)
sys.exit(1 if failed else 0)
