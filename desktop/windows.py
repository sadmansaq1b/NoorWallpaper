"""Windows: wallpaper, screen, engine lock and window details."""
import ctypes
import os
import shutil
import sys
import time
import zlib
from pathlib import Path

NEW_NAME_EACH_TIME = False
HAS_INSTALLER = True
HAS_WIDGET = True


def data_dir() -> Path:
    """%LOCALAPPDATA%\\NoorWallpaper. If the app was installed on another drive, C: may well be full, so
    the data is there too: in the folder "data" next to the app. noor.iss has the same rule."""
    usual = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "NoorWallpaper"
    app = Path(sys.executable).parent
    if not getattr(sys, "frozen", False) or app.drive.lower() == usual.drive.lower():
        return usual
    here = app / "data"
    if not here.exists() and (usual / "config.json").exists():
        try:  # installed on C: before: bring the settings, history and photos along, and leave the old ones
            tmp = app / f"data.{os.getpid()}.tmp"
            shutil.copytree(usual, tmp, ignore=shutil.ignore_patterns("wallpaper_*.png", "engine.*", "widget.lock", "*.tmp*"))
            tmp.rename(here)
        except OSError:  # another Noor process was first
            shutil.rmtree(tmp, ignore_errors=True)
    return here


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


def work_area() -> tuple[int, int, int, int]:
    """The main screen without the taskbar: left, top, right, bottom."""
    from ctypes import wintypes
    r = wintypes.RECT()
    if ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0) and r.right > r.left and r.bottom > r.top:
        return r.left, r.top, r.right, r.bottom
    return (0, 0, *screen_size())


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


def style_window(root, dark=True):
    try:  # title bar in the colour of the window: Windows 10 20H1+ uses attribute 20, 1809-1909 used 19
        hwnd = int(root.wm_frame(), 16)
        val = ctypes.c_int(int(dark))
        for attr in (20, 19):
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val), ctypes.sizeof(val)) == 0:
                break
        # nudge the non-client area to repaint with the new colour
        ctypes.windll.user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0027)  # NOMOVE|NOSIZE|NOZORDER|FRAMECHANGED
    except Exception:
        pass


def set_autostart(on: bool, command: list[str]):
    pass  # the installer (or install.bat) makes a Startup shortcut


def uninstall(exe: Path):
    """Inno Setup's uninstaller asks everything itself."""
    found = sorted(exe.parent.glob("unins*.exe"))
    if not found:
        raise OSError("use Windows Settings, Apps")
    os.startfile(str(found[-1]))


def clock24() -> bool:
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\International") as k:
            return "H" in winreg.QueryValueEx(k, "sShortTime")[0]
    except OSError:
        return True


def widget_host():
    """The hidden window that the widget's pieces belong to."""
    import tkinter as tk
    ctypes.windll.user32.GetForegroundWindow.restype = ctypes.c_void_p
    before = ctypes.windll.user32.GetForegroundWindow()  # Tk may take the focus from here on
    host = tk.Tk()
    host.withdraw()
    host.before = before
    return host


class Overlay:
    """A picture with see-through parts on the desktop, behind every other window. It can be dragged;
    a click calls on_click and a double click on_open."""
    EX_STYLE = 0x00080000 | 0x00000080 | 0x08000000  # layered, not in the taskbar, never takes the focus

    def __init__(self, host):
        import tkinter as tk
        self.before = host.before
        self.root = tk.Toplevel(host)
        self.root.withdraw()
        self.root.overrideredirect(True)
        self.root.title("Noor widget")
        self.dragging = None
        self.at = (0, 0)
        self.on_moved = self.on_open = self.on_click = lambda *_: None
        self.root.bind("<Button-1>", self._press)
        self.root.bind("<B1-Motion>", self._drag)
        self.root.bind("<ButtonRelease-1>", self._release)
        self.root.bind("<Double-Button-1>", lambda e: self.on_open())
        self.close = self.root.destroy
        self.hwnd = None

    def _attach(self):
        """Owned by the desktop, so "show desktop" (Win+D) doesn't hide it."""
        self.root.geometry("1x1+0+0")
        self.root.update_idletasks()
        self.hwnd = ctypes.c_void_p(int(self.root.wm_frame(), 16))
        u = ctypes.windll.user32
        u.FindWindowW.restype = ctypes.c_void_p
        u.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
        u.SetWindowLongPtrW(self.hwnd, -20, self.EX_STYLE)
        u.SetWindowLongPtrW(self.hwnd, -8, u.FindWindowW("Progman", None))
        # Appear without taking the focus from what you are doing: a disabled window can't get it.
        # Tk may still ask for it a moment later, so then it is handed back.
        u.EnableWindow(self.hwnd, False)
        u.ShowWindow(self.hwnd, 4)

        def settle(enable):
            if self.before and u.GetForegroundWindow() == self.hwnd.value:
                u.SetForegroundWindow(ctypes.c_void_p(self.before))
            if enable:
                u.EnableWindow(self.hwnd, True)
        self.root.update()
        settle(False)
        self.root.after(300, settle, True)
        self.root.after(600, settle, False)

    def _place(self, x, y):
        HWND_BOTTOM, NOSIZE_NOACTIVATE = ctypes.c_void_p(1), 0x0001 | 0x0010
        self.at = (x, y)
        ctypes.windll.user32.SetWindowPos(self.hwnd, HWND_BOTTOM, x, y, 0, 0, NOSIZE_NOACTIVATE)

    def show(self, picture, at):
        """picture is RGBA; Windows wants BGRA with the colours already multiplied by the alpha."""
        from ctypes import wintypes as w

        from PIL import Image, ImageChops
        if self.hwnd is None:
            self._attach()
        r, g, b, a = picture.split()
        raw = Image.merge("RGBA", [ImageChops.multiply(c, a) for c in (b, g, r)] + [a]).tobytes()

        class Header(ctypes.Structure):
            _fields_ = [("size", w.DWORD), ("width", w.LONG), ("height", w.LONG), ("planes", w.WORD), ("bits", w.WORD),
                        ("compression", w.DWORD), ("image", w.DWORD), ("x", w.LONG), ("y", w.LONG),
                        ("used", w.DWORD), ("important", w.DWORD)]
        u, gdi = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("gdi32")
        for f in (gdi.CreateCompatibleDC, gdi.CreateDIBSection, gdi.SelectObject):
            f.restype = ctypes.c_void_p
        gdi.CreateDIBSection.argtypes = [ctypes.c_void_p, ctypes.c_void_p, w.UINT, ctypes.c_void_p, ctypes.c_void_p, w.DWORD]
        gdi.SelectObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        gdi.DeleteObject.argtypes = gdi.DeleteDC.argtypes = gdi.CreateCompatibleDC.argtypes = [ctypes.c_void_p]
        u.UpdateLayeredWindow.argtypes = [ctypes.c_void_p] * 5 + [ctypes.c_void_p, w.DWORD, ctypes.c_void_p, w.DWORD]
        head = Header(ctypes.sizeof(Header), picture.width, -picture.height, 1, 32)
        bits = ctypes.c_void_p()
        dc = gdi.CreateCompatibleDC(None)
        bitmap = gdi.CreateDIBSection(dc, ctypes.byref(head), 0, ctypes.byref(bits), None, 0)
        old = gdi.SelectObject(dc, bitmap)
        try:
            ctypes.memmove(bits, raw, len(raw))
            pos, size, zero = w.POINT(*at), w.SIZE(*picture.size), w.POINT(0, 0)
            blend = (ctypes.c_ubyte * 4)(0, 0, 255, 1)  # over, using the picture's own alpha
            if not u.UpdateLayeredWindow(self.hwnd, None, ctypes.byref(pos), ctypes.byref(size), dc,
                                         ctypes.byref(zero), 0, blend, 2):
                raise ctypes.WinError(ctypes.get_last_error())
        finally:
            gdi.SelectObject(dc, old)
            gdi.DeleteObject(bitmap)
            gdi.DeleteDC(dc)
        self._place(*at)

    def _press(self, e):
        self.dragging = (e.x_root - self.at[0], e.y_root - self.at[1], self.at)

    def _drag(self, e):
        if self.dragging:
            self._place(e.x_root - self.dragging[0], e.y_root - self.dragging[1])

    def _release(self, _):
        if self.dragging:
            before, self.dragging = self.dragging[2], None
            self._place(*self.at)  # a click brings a window forward: put it back behind the others
            if abs(self.at[0] - before[0]) + abs(self.at[1] - before[1]) > 4:
                self.on_moved(*self.at)
            else:
                self.on_click()
