"""Kill switch: a plain file that a person can create to stop the bot.

The bot checks for the file before every new order. Creating the file is the
stop signal; deleting it is not done by the bot, so a restart does not quietly
clear it.
"""

from pathlib import Path


def kill_switch_active(path):
    """True if the kill-switch file exists."""
    return Path(path).exists()


def engage_kill_switch(path):
    """Create the kill-switch file (what a person would do by hand)."""
    Path(path).touch()
