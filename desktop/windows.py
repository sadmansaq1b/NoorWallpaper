"""Windows: wallpaper, screen, engine lock and window details."""
import ctypes
import os
import time
import zlib
from pathlib import Path

NEW_NAME_EACH_TIME = False
HAS_INSTALLER = True


def data_dir() -> Path:
    return Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "NoorWallpaper"


def prepare():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # per-monitor aware
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def screen_size() -> tuple[int, int]:
    u = ctypes.windll.user32
    w, h = u.GetSystemMetrics(0), u.GetSystemMetrics(1)
    return (w, h) if w > 0 and h > 0 else (1920, 1080)


def set_wallpaper(path: Path):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\Desktop", 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, "WallpaperStyle", 0, winreg.REG_SZ, "10")  # fill
        winreg.SetValueEx(k, "TileWallpaper", 0, winreg.REG_SZ, "0")
    SPI_SETDESKWALLPAPER, SPIF_UPDATE_SENDCHANGE = 20, 3
    if not ctypes.windll.user32.SystemParametersInfoW(SPI_SETDESKWALLPAPER, 0, str(path), SPIF_UPDATE_SENDCHANGE):
        raise ctypes.WinError()


def lock(path: Path):
    import msvcrt
    fh = open(path, "a+")
    fh.seek(0)  # always the same byte: "a+" opens at the end, which moves as the pid is written
    try:
        msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        fh.close()
        return None
    fh.seek(0); fh.truncate(); fh.write(str(os.getpid())); fh.flush()
    return fh  # held open (and locked) until the process exits


def _stop_event(data: Path, create: bool):
    """Named event that asks the running engine to exit. One per data folder."""
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateEventW.restype = k.OpenEventW.restype = ctypes.c_void_p
    name = f"Local\\NoorWallpaperStop-{zlib.crc32(str(data).lower().encode()):08x}"
    h = k.CreateEventW(None, True, False, name) if create else k.OpenEventW(0x0002, False, name)
    return k, ctypes.c_void_p(h) if h else None


class Stopper:
    def __init__(self, data: Path):
        self.k, self.event = _stop_event(data, create=True)

    def wait(self, seconds: float) -> bool:
        if self.event is None:
            time.sleep(seconds)
            return False
        return self.k.WaitForSingleObject(self.event, int(seconds * 1000)) == 0


def ask_to_stop(data: Path, lock_path: Path) -> bool:
    k, h = _stop_event(data, create=False)
    if not h:  # an engine from before 1.2 has no such event
        return False
    k.SetEvent(h)
    k.CloseHandle(h)
    return True


def trim_memory():
    try:  # hand pages back to Windows
        ctypes.windll.psapi.EmptyWorkingSet(ctypes.windll.kernel32.GetCurrentProcess())
    except Exception:
        pass


def open_folder(path: Path):
    os.startfile(path)


def load_fonts(paths):
    for p in paths:
        try:
            ctypes.windll.gdi32.AddFontResourceExW(str(p), 0x10, 0)  # FR_PRIVATE
        except Exception:
            pass


def style_window(root):
    try:  # dark title bar: Windows 10 20H1+ uses attribute 20, 1809-1909 used 19
        hwnd = int(root.wm_frame(), 16)
        val = ctypes.c_int(1)
        for attr in (20, 19):
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val), ctypes.sizeof(val)) == 0:
                break
        # nudge the non-client area to repaint with the new colour
        ctypes.windll.user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0027)  # NOMOVE|NOSIZE|NOZORDER|FRAMECHANGED
    except Exception:
        pass


def set_autostart(on: bool, command: list[str]):
    pass  # the installer (or install.bat) makes a Startup shortcut
