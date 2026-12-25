"""Late-entry guard: skip a signal that is acted on too late, or after the
price has already run away from the planned entry.

ALL THRESHOLDS IN THIS FILE ARE MADE UP FOR ILLUSTRATION. Pick your own from
your own testing.

Each decision is labelled "live" or "replayed". A replayed decision is one the
bot makes after catching up on bars it missed (for example after the computer
slept). Replayed decisions are logged separately so they are not counted as if
the bot had been awake and trading at the time.
"""

from dataclasses import dataclass

# Illustrative only.
EXAMPLE_MAX_LATENESS_SECONDS = 60
EXAMPLE_MAX_CHASE_FRACTION = 0.005  # price may be at most 0.5% past the planned entry


@dataclass(frozen=True)
class EntryDecision:
    take: bool
    label: str  # "live" or "replayed"
    reason: str


class LateEntryGuard:
    def __init__(
        self,
        max_lateness_seconds=EXAMPLE_MAX_LATENESS_SECONDS,
        max_chase_fraction=EXAMPLE_MAX_CHASE_FRACTION,
    ):
        self.max_lateness_seconds = max_lateness_seconds
        self.max_chase_fraction = max_chase_fraction

    def decide(self, signal_time, now, planned_entry, current_price, side="buy", replayed=False):
        """Decide whether a long ("buy") or short ("sell") entry may still be taken.

        signal_time: when the signal's bar closed (Unix seconds).
        now:         when the bot is actually deciding.
        """
        if side not in ("buy", "sell"):
            raise ValueError("side must be 'buy' or 'sell'")
        if planned_entry <= 0:
            raise ValueError("planned_entry must be positive")
        label = "replayed" if replayed else "live"

        late_by = now - signal_time
        if late_by < 0:
            return EntryDecision(False, label, "decision time is before the signal (check the clocks)")
        if late_by > self.max_lateness_seconds:
            return EntryDecision(False, label, f"too late: {late_by:.0f}s after the signal")

        if side == "buy":
            chase = (current_price - planned_entry) / planned_entry
        else:
            chase = (planned_entry - current_price) / planned_entry
        if chase > self.max_chase_fraction:
            return EntryDecision(False, label, f"price ran {chase:.2%} past the planned entry")

        return EntryDecision(True, label, "on time and price still close to the planned entry")
