# PyInstaller recipe for Windows, macOS and Linux. Run it through tools/build_app.py.
import json
import re
import sys
from pathlib import Path

from PyInstaller.utils.hooks import copy_metadata

ROOT = Path(SPECPATH).parent
version = re.search(r'^VERSION = "(.+?)"', (ROOT / "engine.py").read_text(encoding="utf-8"), re.M)[1]

datas = [(str(ROOT / f), ".") for f in ("content.json", "library.json", "bangla.json", "words_bn.json", "LICENSE", "NOTICE.md")]
datas += [(str(ROOT / "fonts"), "fonts"), (str(ROOT / "packaging" / "noor.png"), "packaging"),
          (str(ROOT / "backgrounds" / "README.md"), "backgrounds")]
# Only the public-domain photos listed in sources/photos.json. Anything else in backgrounds/
# (the Pexels and Unsplash photos, your own) must not be redistributed.
for p in json.loads((ROOT / "sources" / "photos.json").read_text(encoding="utf-8")):
    folder = "" if p["mood"] == "general" else p["mood"]
    src = (ROOT / "build" / "photos" / folder / p["file"]).with_suffix(".webp")
    if not src.exists():
        raise SystemExit(f"missing {src}: run python tools/pack_photos.py")
    datas.append((str(src), f"backgrounds/{folder}".rstrip("/")))
datas += [(str(ROOT / "sources" / f), "sources") for f in ("photos.json", "looks.json")]
datas += [ (str(ROOT / "wallpapers" / "kinds.json"), "wallpapers")]
# Noor's own wallpapers, which are in the repo
own = ROOT / "wallpapers" / "desktop"
for src in own.rglob("*.jpg"):
    datas.append((str(src), (Path("backgrounds") / src.relative_to(own).parent).as_posix()))
if sys.platform == "win32":
    datas.append((str(ROOT / "packaging" / "noor.ico"), "packaging"))
for pkg in ("pillow", "hijridate", "uharfbuzz", "freetype-py"):  # carries their licences
    datas += copy_metadata(pkg)

info = None
if sys.platform == "win32":
    from PyInstaller.utils.win32.versioninfo import (FixedFileInfo, StringFileInfo, StringStruct, StringTable,
                                                     VarFileInfo, VarStruct, VSVersionInfo)
    nums = tuple(int(n) for n in version.split(".")) + (0,)
    info = VSVersionInfo(
        ffi=FixedFileInfo(filevers=nums, prodvers=nums),
        kids=[StringFileInfo([StringTable("040904B0", [
            StringStruct("CompanyName", "SiF8 Labs"),
            StringStruct("LegalCopyright", "© 2026 Sadman Saqib Sifat. GPL-3.0."),
            StringStruct("ProductName", "Noor al-Qalb"), StringStruct("FileDescription", "Noor al-Qalb"),
            StringStruct("FileVersion", version), StringStruct("ProductVersion", version),
            StringStruct("OriginalFilename", "NoorWallpaper.exe")])]),
            VarFileInfo([VarStruct("Translation", [1033, 1200])])])

icon = str(ROOT / "packaging" / ("noor.ico" if sys.platform == "win32" else "noor.png"))
a = Analysis([str(ROOT / "packaging" / "app.py")], pathex=[str(ROOT)], datas=datas,
             hiddenimports=["wallpaper_core", "library", "widget", "prayer", "weather", "icons",
                            "PIL._tkinter_finder"], excludes=["numpy", "unittest", "pydoc", "test"])
exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name="NoorWallpaper", console=False, upx=False,
          icon=icon, version=info)
app = COLLECT(exe, a.binaries, a.datas, name="NoorWallpaper", upx=False)
if sys.platform == "darwin":
    BUNDLE(app, name="Noor al-Qalb.app", icon=icon, bundle_identifier="io.github.sadmansaq1b.noorwallpaper",
           version=version, info_plist={"NSHighResolutionCapable": True,
                                        "NSHumanReadableCopyright": "© 2026 Sadman Saqib Sifat. GPL-3.0.",
                                        "LSApplicationCategoryType": "public.app-category.lifestyle"})
