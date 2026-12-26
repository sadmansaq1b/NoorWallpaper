"""Everything that differs between Windows, macOS and Linux. The rest of the code is shared.

Each module has the same functions:
    data_dir()                 folder for the user's files
    prepare()                  once per process, before measuring the screen or opening a window
    screen_size()              pixels of the main screen
    set_wallpaper(path)
    lock(path)                 an open file while this process is the engine, or None if one is running
    Stopper(data_dir)          .wait(seconds) -> True when the engine was asked to exit
    ask_to_stop(data_dir, lock_path) -> False if a running engine can't be asked
    trim_memory()
    open_folder(path)
    load_fonts(paths)          make font files visible to Tk in this process
    style_window(root, dark=True)
    set_autostart(on, command) start the engine at login
    uninstall(exe)             take the app away, or raise OSError with what to do instead
    clock24()                  does the clock count to 24?
and three constants:
    NEW_NAME_EACH_TIME         True if the desktop ignores a changed file with the same name
    HAS_INSTALLER              True if an installer takes care of autostart
    HAS_WIDGET                 True if there is an Overlay, a widget_host() for them, and a work_area():
                               see-through pictures on the desktop, for widget.py
"""
import sys

if sys.platform == "win32":
    from .windows import *  # noqa: F401,F403
elif sys.platform == "darwin":
    from .mac import *  # noqa: F401,F403
else:
    from .linux import *  # noqa: F401,F403
