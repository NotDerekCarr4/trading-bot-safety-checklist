"""Heartbeat file: the bot writes the time on every loop.

A checker reads the file and reports how old it is. The checker is only useful
if it runs somewhere else: if the bot's computer is off, asleep or frozen, a
checker on that same computer is off, asleep or frozen too.
"""

import json
import os
import time
from pathlib import Path


def write_heartbeat(path, now=None):
    """Write the current time (Unix seconds) to *path*, atomically.

    The file is written to a temporary name and then renamed over the old one,
    so a reader never sees a half-written file.
    """
    path = Path(path)
    now = time.time() if now is None else float(now)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps({"time": now}), encoding="utf-8")
    os.replace(tmp, path)
    return now


def check_heartbeat(path, max_age_seconds, now=None):
    """Return (ok, age_seconds, reason).

    ok is False if the file is missing, unreadable, from the future (clock
    problem) or older than *max_age_seconds*. age_seconds is None when the
    file cannot be read.
    """
    path = Path(path)
    now = time.time() if now is None else float(now)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        written = float(data["time"])
    except FileNotFoundError:
        return False, None, "heartbeat file missing"
    except (OSError, ValueError, KeyError, TypeError):
        return False, None, "heartbeat file unreadable"

    age = now - written
    if age < -5:
        # Small negative ages can come from rounding; a large one means the
        # clocks disagree or the file was written with a wrong time.
        return False, age, "heartbeat is from the future (check the clocks)"
    if age > max_age_seconds:
        return False, age, f"heartbeat is {age:.0f}s old (limit {max_age_seconds:.0f}s)"
    return True, age, "ok"
