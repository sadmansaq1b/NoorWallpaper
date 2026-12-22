"""Build the Windows app and its installer.

    pip install -r requirements.txt pyinstaller
    python get_backgrounds.py --moods     # the photos that go into the installer
    python tools/build_windows.py         # -> dist/NoorWallpaper-Setup-<version>.exe

Needs Inno Setup 6 (https://jrsoftware.org/isinfo.php). Set ISCC to the path of ISCC.exe if it
isn't in one of the usual places.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def find_iscc() -> str:
    places = [os.environ.get("ISCC"), shutil.which("ISCC"),
              *(Path(os.environ[v]) / sub / "ISCC.exe" for v, sub in (
                  ("LOCALAPPDATA", "Programs/Inno Setup 6"), ("ProgramFiles(x86)", "Inno Setup 6"),
                  ("ProgramFiles", "Inno Setup 6")) if v in os.environ)]
    for p in places:
        if p and Path(p).exists():
            return str(p)
    raise SystemExit("Inno Setup 6 not found. Install it or set ISCC to the path of ISCC.exe.")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=ROOT / "dist", help="folder for the installer")
    ap.add_argument("--work", type=Path, default=ROOT / "build", help="folder for the unpacked app")
    ap.add_argument("--installer-only", action="store_true", help="reuse the app already in --work")
    ap.add_argument("--define", action="append", default=[], metavar="NAME=VALUE", help="extra Inno Setup define")
    args = ap.parse_args()
    out, work = args.out.resolve(), args.work.resolve()
    iscc = find_iscc()
    version = re.search(r'^VERSION = "(.+?)"', (ROOT / "engine.py").read_text(encoding="utf-8"), re.M)[1]
    if not args.installer_only:
        subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--log-level", "WARN",
                        "--distpath", work / "app", "--workpath", work / "pyinstaller",
                        ROOT / "packaging" / "noor.spec"], check=True)
    subprocess.run([iscc, "/Qp", f"/DAppVersion={version}", f"/DSource={work / 'app' / 'NoorWallpaper'}",
                    f"/DOut={out}", *(f"/D{d}" for d in args.define), ROOT / "packaging" / "noor.iss"], check=True)
    print(out / f"NoorWallpaper-Setup-{version}.exe")


if __name__ == "__main__":
    main()
