"""Single-instance lock: stop a second copy of the bot from starting.

Two copies of the same bot can send the same order twice. The lock is held by
the operating system on an open file, so it is released automatically if the
process dies, even if it crashes. A leftover lock *file* therefore does not
block the next start; only a lock still held by a running process does.
"""

import os

try:
    import fcntl  # Unix
except ImportError:  # Windows
    fcntl = None
    import msvcrt


class AlreadyRunning(RuntimeError):
    """Raised when another process already holds the lock."""


class SingleInstanceLock:
    def __init__(self, path):
        self.path = str(path)
        self._fh = None

    def acquire(self):
        fh = open(self.path, "a+")
        try:
            if fcntl is not None:
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            else:
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            fh.close()
            raise AlreadyRunning(f"another copy holds {self.path}") from None
        fh.seek(0)
        fh.truncate()
        fh.write(str(os.getpid()))
        fh.flush()
        self._fh = fh
        return self

    def release(self):
        if self._fh is None:
            return
        try:
            if fcntl is not None:
                fcntl.flock(self._fh.fileno(), fcntl.LOCK_UN)
            else:
                self._fh.seek(0)
                msvcrt.locking(self._fh.fileno(), msvcrt.LK_UNLCK, 1)
        finally:
            self._fh.close()
            self._fh = None

    def __enter__(self):
        return self.acquire()

    def __exit__(self, *exc):
        self.release()
        return False
