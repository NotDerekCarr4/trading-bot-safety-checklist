"""Small, generic safety helpers for an unattended trading bot.

Standard library only. These are teaching examples, not a trading system.
"""

from .daily_loss import LossLimits
from .heartbeat import check_heartbeat, write_heartbeat
from .kill_switch import kill_switch_active
from .late_entry import EntryDecision, LateEntryGuard
from .single_instance import AlreadyRunning, SingleInstanceLock
from .stale_price import price_is_stale

__all__ = [
    "AlreadyRunning",
    "EntryDecision",
    "LateEntryGuard",
    "LossLimits",
    "SingleInstanceLock",
    "check_heartbeat",
    "kill_switch_active",
    "price_is_stale",
    "write_heartbeat",
]
