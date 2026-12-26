"""macOS, through its own frameworks with ctypes, so no extra packages and no permission prompts."""
import ctypes
import ctypes.util
import os
import plistlib
import subprocess
from pathlib import Path

from .posix import Stopper, ask_to_stop, lock  # noqa: F401

NEW_NAME_EACH_TIME = True  # macOS keeps showing its cached copy of a path it has seen
HAS_INSTALLER = False
HAS_WIDGET = False
AGENT = "io.github.sadmansaq1b.noorwallpaper"


def _load(name):
    return ctypes.cdll.LoadLibrary(f"/System/Library/Frameworks/{name}.framework/{name}")


def data_dir() -> Path:
    return Path.home() / "Library" / "Application Support" / "NoorWallpaper"


def prepare():
    pass


def screen_size() -> tuple[int, int]:
    cg = _load("CoreGraphics")
    cg.CGMainDisplayID.restype = ctypes.c_uint32
    cg.CGDisplayCopyDisplayMode.argtypes, cg.CGDisplayCopyDisplayMode.restype = [ctypes.c_uint32], ctypes.c_void_p
    for f in (cg.CGDisplayModeGetPixelWidth, cg.CGDisplayModeGetPixelHeight):
        f.argtypes, f.restype = [ctypes.c_void_p], ctypes.c_size_t
    mode = cg.CGDisplayCopyDisplayMode(cg.CGMainDisplayID())
    if not mode:
        return (1920, 1080)
    w, h = cg.CGDisplayModeGetPixelWidth(mode), cg.CGDisplayModeGetPixelHeight(mode)
    cg.CGDisplayModeRelease.argtypes = [ctypes.c_void_p]
    cg.CGDisplayModeRelease(mode)
    return (w, h) if w and h else (1920, 1080)


class _ObjC:
    """Just enough of the Objective-C runtime to call a few AppKit methods."""

    def __init__(self):
        _load("AppKit")
        self.rt = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc") or "/usr/lib/libobjc.A.dylib")
        for f in (self.rt.objc_getClass, self.rt.sel_registerName):
            f.argtypes, f.restype = [ctypes.c_char_p], ctypes.c_void_p
        self.address = ctypes.cast(self.rt.objc_msgSend, ctypes.c_void_p).value

    def cls(self, name):
        return self.rt.objc_getClass(name.encode())

    def send(self, obj, sel, *args, types=(), returns=ctypes.c_void_p):
        proto = ctypes.CFUNCTYPE(returns, ctypes.c_void_p, ctypes.c_void_p, *types)
        return proto(self.address)(obj, self.rt.sel_registerName(sel.encode()), *args)


def set_wallpaper(path: Path):
    o, P = _ObjC(), ctypes.c_void_p
    pool = o.send(o.send(o.cls("NSAutoreleasePool"), "alloc"), "init")
    try:
        text = o.send(o.cls("NSString"), "stringWithUTF8String:", str(path).encode(), types=(ctypes.c_char_p,))
        url = o.send(o.cls("NSURL"), "fileURLWithPath:", text, types=(P,))
        space = o.send(o.cls("NSWorkspace"), "sharedWorkspace")
        options = o.send(o.cls("NSDictionary"), "dictionary")
        screens = o.send(o.cls("NSScreen"), "screens")
        n = o.send(screens, "count", returns=ctypes.c_ulong)
        done = 0
        for i in range(n):
            screen = o.send(screens, "objectAtIndex:", i, types=(ctypes.c_ulong,))
            done += bool(o.send(space, "setDesktopImageURL:forScreen:options:error:", url, screen, options, None,
                                types=(P, P, P, P), returns=ctypes.c_bool))
        if not done:
            raise OSError(f"macOS did not accept the wallpaper ({n} screens)")
    finally:
        o.send(pool, "drain", returns=None)


def trim_memory():
    try:
        lib = ctypes.CDLL(None)
        lib.malloc_zone_pressure_relief.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
        lib.malloc_zone_pressure_relief(None, 0)
    except Exception:
        pass


def open_folder(path: Path):
    subprocess.Popen(["open", str(path)])


def load_fonts(paths):
    try:
        cf, ct = _load("CoreFoundation"), _load("CoreText")
        cf.CFURLCreateFromFileSystemRepresentation.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_long,
                                                               ctypes.c_bool]
        cf.CFURLCreateFromFileSystemRepresentation.restype = ctypes.c_void_p
        ct.CTFontManagerRegisterFontsForURL.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p]
        for p in paths:
            raw = os.fsencode(p)
            url = cf.CFURLCreateFromFileSystemRepresentation(None, raw, len(raw), False)
            ct.CTFontManagerRegisterFontsForURL(url, 1, None)  # for this process only
    except Exception:
        pass


def style_window(root, dark=True):
    pass


def set_autostart(on: bool, command: list[str]):
    """A LaunchAgent. It takes effect at the next login; the app starts the engine itself until then."""
    plist = Path.home() / "Library" / "LaunchAgents" / f"{AGENT}.plist"
    if not on:
        plist.unlink(missing_ok=True)
        return
    # run from the disk image, or from the random folder macOS uses for a not yet moved download
    if command[0].startswith("/Volumes/") or "/AppTranslocation/" in command[0]:
        return
    data = plistlib.dumps({"Label": AGENT, "ProgramArguments": command, "RunAtLoad": True,
                           "ProcessType": "Background"})
    if not plist.exists() or plist.read_bytes() != data:
        plist.parent.mkdir(parents=True, exist_ok=True)
        plist.write_bytes(data)


def uninstall(exe: Path):
    """Put the app in the Trash."""
    app = next((p for p in exe.parents if p.suffix == ".app"), None)
    if app is None or str(app).startswith("/Volumes/"):
        raise OSError("drag Noor al-Qalb from Applications to the Trash")
    o, P = _ObjC(), ctypes.c_void_p
    pool = o.send(o.send(o.cls("NSAutoreleasePool"), "alloc"), "init")
    try:
        text = o.send(o.cls("NSString"), "stringWithUTF8String:", str(app).encode(), types=(ctypes.c_char_p,))
        url = o.send(o.cls("NSURL"), "fileURLWithPath:", text, types=(P,))
        files = o.send(o.cls("NSFileManager"), "defaultManager")
        if not o.send(files, "trashItemAtURL:resultingItemURL:error:", url, None, None, types=(P, P, P),
                      returns=ctypes.c_bool):
            raise OSError("drag Noor al-Qalb from Applications to the Trash")
    finally:
        o.send(pool, "drain", returns=None)


def clock24() -> bool:
    return True
