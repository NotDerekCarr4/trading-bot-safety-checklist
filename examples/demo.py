"""A fake trading bot that uses the safety helpers. No broker, no network.

Run from the repo folder:

    python examples/demo.py

It uses a made-up clock and made-up prices, and prints what the bot would do.
"""

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bot_safety import (  # noqa: E402
    AlreadyRunning,
    LateEntryGuard,
    LossLimits,
    SingleInstanceLock,
    check_heartbeat,
    kill_switch_active,
    price_is_stale,
    write_heartbeat,
)
from bot_safety.kill_switch import engage_kill_switch  # noqa: E402

T0 = 1_800_000_000  # a made-up start time, in Unix seconds


def say(clock, text):
    print(f"[t+{clock - T0:4.0f}s] {text}")


def main():
    work = Path(tempfile.mkdtemp(prefix="bot-safety-demo-"))
    heartbeat = work / "heartbeat.json"
    stop_file = work / "STOP"
    lock_file = work / "bot.lock"

    # 1. Single instance: a second copy must refuse to start.
    first = SingleInstanceLock(lock_file).acquire()
    say(T0, "first copy started and holds the lock")
    try:
        SingleInstanceLock(lock_file).acquire()
        say(T0, "ERROR: second copy started")
    except AlreadyRunning:
        say(T0, "second copy refused to start: lock is held")

    # 2. Heartbeat: fresh, then stale after the bot stops writing it.
    limits = LossLimits(start_of_day_equity=10_000, daily_loss_limit=200,
                        max_open_risk=300, max_positions=2)
    guard = LateEntryGuard()  # illustrative thresholds
    clock = T0
    equity = 10_000
    open_positions = 0
    open_risk = 0

    # Made-up events: (seconds after start, what happens, details)
    events = [
        (0, "signal", dict(signal_age=5, planned=50.00, price=50.05, price_age=1, replayed=False)),
        (30, "signal", dict(signal_age=150, planned=20.00, price=20.02, price_age=1, replayed=True)),
        (60, "signal", dict(signal_age=10, planned=80.00, price=80.90, price_age=1, replayed=False)),
        (90, "signal", dict(signal_age=10, planned=30.00, price=30.01, price_age=45, replayed=False)),
        (120, "loss", dict(equity=9_780)),
        (150, "signal", dict(signal_age=5, planned=40.00, price=40.00, price_age=1, replayed=False)),
        (180, "kill", dict()),
        (210, "signal", dict(signal_age=5, planned=40.00, price=40.00, price_age=1, replayed=False)),
    ]

    for offset, kind, d in events:
        clock = T0 + offset
        write_heartbeat(heartbeat, now=clock)

        if kind == "loss":
            equity = d["equity"]
            hit = limits.daily_limit_hit(equity)
            say(clock, f"equity now {equity:,}: daily loss {limits.day_loss(equity):,.0f}, limit hit: {hit}")
            continue

        if kind == "kill":
            engage_kill_switch(stop_file)
            say(clock, "someone created the STOP file (kill switch)")
            continue

        if kill_switch_active(stop_file):
            say(clock, "signal ignored: kill switch is on")
            continue

        if price_is_stale(clock - d["price_age"], clock, max_age_seconds=10):
            say(clock, f"signal skipped: price is {d['price_age']}s old")
            continue

        decision = guard.decide(clock - d["signal_age"], clock, d["planned"], d["price"],
                                replayed=d["replayed"])
        if not decision.take:
            say(clock, f"signal skipped [{decision.label}]: {decision.reason}")
            continue

        new_risk = 100  # made-up risk for one trade
        ok, why = limits.allow_entry(equity, open_positions, open_risk, new_risk)
        if not ok:
            say(clock, f"signal skipped [{decision.label}]: {why}")
            continue

        open_positions += 1
        open_risk += new_risk
        say(clock, f"would buy [{decision.label}]: {decision.reason} "
                   f"(positions {open_positions}, open risk {open_risk})")

    # 3. The outside checker: pretend the bot stopped writing heartbeats.
    for later in (5, 120):
        ok, age, reason = check_heartbeat(heartbeat, max_age_seconds=60, now=clock + later)
        say(clock + later, f"outside checker: ok={ok}, {reason}")

    first.release()
    say(clock + later, "first copy stopped and released the lock")


if __name__ == "__main__":
    main()
