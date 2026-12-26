"""Linux: GNOME, KDE Plasma, XFCE, Cinnamon, MATE, LXQt, LXDE, sway, and feh for the rest."""
import ctypes
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from .posix import Stopper, ask_to_stop, lock  # noqa: F401

NEW_NAME_EACH_TIME = True  # most desktops only reload when the path changes
HAS_INSTALLER = False
HAS_WIDGET = False


def _env() -> dict:
    """The environment without the library path of the packaged app, for the system's own tools."""
    env = dict(os.environ)
    if getattr(sys, "frozen", False):
        old = env.pop("LD_LIBRARY_PATH_ORIG", None)  # saved there by PyInstaller
        env.pop("LD_LIBRARY_PATH", None)
        if old:
            env["LD_LIBRARY_PATH"] = old
    return env


def _run(*cmd) -> str | None:
    """Output of the command, or None if it is missing or failed."""
    if not shutil.which(cmd[0]):
        return None
    try:
        r = subprocess.run(cmd, env=_env(), capture_output=True, text=True, timeout=20)
        return r.stdout if r.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def data_dir() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "NoorWallpaper"


def prepare():
    pass


def screen_size() -> tuple[int, int]:
    out = _run("xrandr", "--current") or ""
    m = re.search(r" connected primary (\d+)x(\d+)\+", out) or re.search(r" connected (\d+)x(\d+)\+", out)
    if m:
        return int(m[1]), int(m[2])
    for status in sorted(Path("/sys/class/drm").glob("card*-*/status")):
        try:
            if status.read_text().strip() == "connected":
                w, h = re.match(r"(\d+)x(\d+)", (status.parent / "modes").read_text()).groups()
                return int(w), int(h)
        except (OSError, AttributeError):
            pass
    return (1920, 1080)


# ── wallpaper, one function per family of desktops ───────────────────
def _gsettings(schema, key, value) -> bool:
    return _run("gsettings", "set", schema, key, value) is not None


def _gnome(path):
    s, uri = "org.gnome.desktop.background", path.as_uri()
    _gsettings(s, "picture-options", "zoom")
    _gsettings(s, "picture-uri-dark", uri)  # GNOME 42+, for the dark style
    return _gsettings(s, "picture-uri", uri)


def _cinnamon(path):
    _gsettings("org.cinnamon.desktop.background", "picture-options", "zoom")
    return _gsettings("org.cinnamon.desktop.background", "picture-uri", path.as_uri())


def _mate(path):
    _gsettings("org.mate.background", "picture-options", "zoom")
    return _gsettings("org.mate.background", "picture-filename", str(path))


def _kde(path):
    if _run("plasma-apply-wallpaperimage", str(path)) is not None:
        return True
    js = ('for (const d of desktops()) { d.wallpaperPlugin = "org.kde.image";'
          ' d.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];'
          f' d.writeConfig("Image", "{path.as_uri()}"); }}')
    return any(_run(q, "org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell.evaluateScript", js) is not None
               for q in ("qdbus6", "qdbus", "qdbus-qt5"))


def _xfce(path):
    props = set(re.findall(r"^\S+/last-image$", _run("xfconf-query", "-c", "xfce4-desktop", "-l") or "", re.M))
    # monitors of a session that never had its wallpaper changed have no property yet
    for name in re.findall(r"^(\S+) connected", _run("xrandr", "--current") or "", re.M):
        props.add(f"/backdrop/screen0/monitor{name}/workspace0/last-image")
    ok = False
    for p in sorted(props):
        ok |= _run("xfconf-query", "-c", "xfce4-desktop", "-p", p, "-n", "-t", "string", "-s", str(path)) is not None
        _run("xfconf-query", "-c", "xfce4-desktop", "-p", p.replace("last-image", "image-style"),
             "-n", "-t", "int", "-s", "5")  # zoomed
    return ok


def _lxqt(path):
    return _run("pcmanfm-qt", "--set-wallpaper", str(path), "--wallpaper-mode=zoom") is not None


def _lxde(path):
    return _run("pcmanfm", "--set-wallpaper", str(path), "--wallpaper-mode=crop") is not None


def _sway(path):
    return _run("swaymsg", "output", "*", "bg", str(path), "fill") is not None


def _feh(path):
    return _run("feh", "--no-fehbg", "--bg-fill", str(path)) is not None


DESKTOPS = [("kde", _kde), ("xfce", _xfce), ("cinnamon", _cinnamon), ("mate", _mate), ("lxqt", _lxqt),
            ("lxde", _lxde), ("sway", _sway), ("gnome", _gnome), ("unity", _gnome), ("budgie", _gnome),
            ("pantheon", _gnome)]


def set_wallpaper(path: Path):
    name = (os.environ.get("XDG_CURRENT_DESKTOP") or os.environ.get("DESKTOP_SESSION") or "").lower()
    for key, setter in DESKTOPS:
        if key in name and setter(path):
            return
    if not _feh(path):
        raise OSError(f"don't know how to set the wallpaper on this desktop ({name or 'unknown'})")


def trim_memory():
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except Exception:
        pass


def open_folder(path: Path):
    if shutil.which("xdg-open"):
        subprocess.Popen(["xdg-open", str(path)], env=_env())


def load_fonts(paths):
    try:  # Tk finds its fonts through fontconfig
        fc = ctypes.CDLL("libfontconfig.so.1")
        fc.FcConfigAppFontAddFile.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        for p in paths:
            fc.FcConfigAppFontAddFile(None, os.fsencode(p))
    except Exception:
        pass


def style_window(root, dark=True):
    pass


def set_autostart(on: bool, command: list[str]):
    entry = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "autostart" / "noor-al-qalb.desktop"
    if not on:
        entry.unlink(missing_ok=True)
        return
    quoted = " ".join('"' + re.sub(r'(["`$\\])', r"\\\1", c) + '"' for c in command)
    text = (f"[Desktop Entry]\nType=Application\nName=Noor al-Qalb\nExec={quoted}\n"
            f"TryExec={command[0]}\nX-GNOME-Autostart-enabled=true\nNoDisplay=true\n")  # skipped if the app is gone
    if not entry.exists() or entry.read_text(encoding="utf-8") != text:
        entry.parent.mkdir(parents=True, exist_ok=True)
        entry.write_text(text, encoding="utf-8")


def uninstall(exe: Path):
    image = os.environ.get("APPIMAGE")
    if image:
        Path(image).unlink()
        return
    if shutil.which("pkexec") and shutil.which("apt-get"):  # asks for the password in a window
        if subprocess.run(["pkexec", "apt-get", "remove", "-y", "noor-al-qalb"], env=_env(),
                          capture_output=True).returncode == 0:
            return
    raise OSError("run: sudo apt remove noor-al-qalb")


def clock24() -> bool:
    return True
