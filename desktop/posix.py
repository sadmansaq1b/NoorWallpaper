"""What macOS and Linux have in common: the engine lock and stopping it."""
import fcntl
import os
import signal
import threading
from pathlib import Path


def lock(path: Path):
    fh = open(path, "a+")
    try:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fh.close()
        return None
    fh.seek(0); fh.truncate(); fh.write(str(os.getpid())); fh.flush()
    return fh


class Stopper:
    def __init__(self, data: Path):
        self.asked = threading.Event()
        signal.signal(signal.SIGTERM, lambda *_: self.asked.set())

    def wait(self, seconds: float) -> bool:
        return self.asked.wait(seconds)


def ask_to_stop(data: Path, lock_path: Path) -> bool:
    try:  # the pid is only trusted while the file is locked, so it can't be a reused one
        with open(lock_path) as fh:
            try:
                fcntl.flock(fh, fcntl.LOCK_SH | fcntl.LOCK_NB)
                return True  # nobody holds it: nothing to stop
            except OSError:
                os.kill(int(fh.read()), signal.SIGTERM)
                return True
    except (OSError, ValueError):
        return False
