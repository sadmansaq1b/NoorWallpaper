"""Build the app and its installers for the system this runs on.

    pip install -r requirements.txt pyinstaller
    python get_backgrounds.py --moods     # the photos that go into the app
    python tools/build_app.py             # -> dist/

Windows  NoorAlQalb-Setup-<version>.exe    needs Inno Setup 6 (https://jrsoftware.org/isinfo.php).
                                              Set ISCC to the path of ISCC.exe if it isn't found.
macOS    NoorAlQalb-<version>-<arch>.dmg
Linux    noor-al-qalb_<version>_amd64.deb   needs dpkg-deb
         NoorAlQalb-<version>-x86_64.AppImage   only if APPIMAGETOOL is the path of appimagetool
                                              (which needs desktop-file-utils)
"""
import argparse
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGING = ROOT / "packaging"


def run(*cmd, **kw):
    subprocess.run([str(c) for c in cmd], check=True, **kw)


def find_iscc() -> str:
    places = [os.environ.get("ISCC"), shutil.which("ISCC"),
              *(Path(os.environ[v]) / sub / "ISCC.exe" for v, sub in (
                  ("LOCALAPPDATA", "Programs/Inno Setup 6"), ("ProgramFiles(x86)", "Inno Setup 6"),
                  ("ProgramFiles", "Inno Setup 6")) if v in os.environ)]
    for p in places:
        if p and Path(p).exists():
            return str(p)
    raise SystemExit("Inno Setup 6 not found. Install it or set ISCC to the path of ISCC.exe.")


def windows(app: Path, out: Path, work: Path, version: str, defines):
    run(find_iscc(), "/Qp", f"/DAppVersion={version}", f"/DSource={app / 'NoorWallpaper'}", f"/DOut={out}",
        *(f"/D{d}" for d in defines), PACKAGING / "noor.iss")


def mac(app: Path, out: Path, work: Path, version: str, _):
    stage = work / "dmg"
    shutil.rmtree(stage, ignore_errors=True)
    stage.mkdir(parents=True)
    run("cp", "-R", app / "Noor al-Qalb.app", stage)  # keeps the links and the signature
    (stage / "Applications").symlink_to("/Applications")
    run("codesign", "--verify", "--deep", "--strict", stage / "Noor al-Qalb.app")
    run("hdiutil", "create", "-volname", "Noor al-Qalb", "-srcfolder", stage, "-ov", "-format", "UDZO",
        out / f"NoorAlQalb-{version}-{'apple-silicon' if platform.machine() == 'arm64' else 'intel'}.dmg")


def linux(app: Path, out: Path, work: Path, version: str, _):
    def lay_out(root: Path, bin_dir: Path):
        """The files both packages share, under root."""
        shutil.rmtree(root, ignore_errors=True)
        shutil.copytree(app / "NoorWallpaper", bin_dir, symlinks=True)
        for src, dest in (("noor-al-qalb.desktop", "usr/share/applications/noor-al-qalb.desktop"),
                          ("noor.png", "usr/share/icons/hicolor/512x512/apps/noor-al-qalb.png")):
            (root / dest).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(PACKAGING / src, root / dest)

    deb = work / "deb"
    lay_out(deb, deb / "opt" / "noor-al-qalb")
    (deb / "usr/bin").mkdir(parents=True)
    (deb / "usr/bin/noor-al-qalb").symlink_to("/opt/noor-al-qalb/NoorWallpaper")
    (deb / "DEBIAN").mkdir()
    size = sum(f.stat().st_size for f in deb.rglob("*") if f.is_file()) // 1024
    (deb / "DEBIAN/control").write_text(
        f"Package: noor-al-qalb\nVersion: {version}\nArchitecture: amd64\nInstalled-Size: {size}\n"
        "Section: utils\nPriority: optional\nDepends: libc6, libx11-6, libxft2, libfontconfig1\n"
        "Recommends: x11-xserver-utils, xdg-utils\n"
        "Maintainer: sadmansaq1b <sadmansaq1b@users.noreply.github.com>\n"
        "Homepage: https://github.com/sadmansaq1b/noor-al-qalb\n"
        "Description: A new wallpaper every day with an ayah and a hadith for your mood\n")
    (deb / "DEBIAN/prerm").write_text(  # not when it is only being updated
        '#!/bin/sh\n[ "$1" = remove ] && pkill -f "^/opt/noor-al-qalb/NoorWallpaper -run"\nexit 0\n')
    (deb / "DEBIAN/prerm").chmod(0o755)
    (deb / "usr/share/doc/noor-al-qalb").mkdir(parents=True)
    shutil.copyfile(ROOT / "NOTICE.md", deb / "usr/share/doc/noor-al-qalb/copyright")
    run("dpkg-deb", "--root-owner-group", "-Zxz", "--build", deb, out / f"noor-al-qalb_{version}_amd64.deb")

    tool = os.environ.get("APPIMAGETOOL")
    if not tool:
        print("APPIMAGETOOL not set: skipping the AppImage")
        return
    img = work / "AppDir"
    lay_out(img, img / "usr" / "bin")
    shutil.copyfile(PACKAGING / "noor-al-qalb.desktop", img / "noor-al-qalb.desktop")
    shutil.copyfile(PACKAGING / "noor.png", img / "noor-al-qalb.png")
    (img / "AppRun").write_text('#!/bin/sh\nexec "$(dirname "$(readlink -f "$0")")/usr/bin/NoorWallpaper" "$@"\n')
    (img / "AppRun").chmod(0o755)
    run(tool, "--appimage-extract-and-run", "--no-appstream", img, out / f"NoorAlQalb-{version}-x86_64.AppImage",
        env=dict(os.environ, ARCH="x86_64"))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=ROOT / "dist", help="folder for the installers")
    ap.add_argument("--work", type=Path, default=ROOT / "build", help="folder for the unpacked app")
    ap.add_argument("--installer-only", action="store_true", help="reuse the app already in --work")
    ap.add_argument("--define", action="append", default=[], metavar="NAME=VALUE", help="extra Inno Setup define")
    args = ap.parse_args()
    out, work = args.out.resolve(), args.work.resolve()
    out.mkdir(parents=True, exist_ok=True)
    version = re.search(r'^VERSION = "(.+?)"', (ROOT / "engine.py").read_text(encoding="utf-8"), re.M)[1]
    if not args.installer_only:
        run(sys.executable, ROOT / "tools" / "pack_photos.py")
        run(sys.executable, "-m", "PyInstaller", "--noconfirm", "--log-level", "WARN", "--distpath", work / "app",
            "--workpath", work / "pyinstaller", PACKAGING / "noor.spec")
    build = {"win32": windows, "darwin": mac}.get(sys.platform, linux)
    build(work / "app", out, work, version, args.define)
    for f in sorted(out.iterdir()):
        print(f"{f.stat().st_size / 1e6:6.1f} MB  {f}")


if __name__ == "__main__":
    main()
