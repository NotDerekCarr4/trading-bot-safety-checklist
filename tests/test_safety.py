"""Tests for the safety helpers. Run with: python -m pytest -q
or, without pytest: python -m unittest discover -s tests -v
"""

import os
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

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


class HeartbeatTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "heartbeat.json"

    def tearDown(self):
        self.dir.cleanup()

    def test_fresh_heartbeat_is_ok(self):
        write_heartbeat(self.path, now=1000)
        ok, age, _ = check_heartbeat(self.path, max_age_seconds=60, now=1030)
        self.assertTrue(ok)
        self.assertEqual(age, 30)

    def test_old_heartbeat_is_stale(self):
        write_heartbeat(self.path, now=1000)
        ok, age, reason = check_heartbeat(self.path, max_age_seconds=60, now=1100)
        self.assertFalse(ok)
        self.assertEqual(age, 100)
        self.assertIn("old", reason)

    def test_missing_heartbeat_is_not_ok(self):
        ok, age, reason = check_heartbeat(self.path, max_age_seconds=60, now=1000)
        self.assertFalse(ok)
        self.assertIsNone(age)
        self.assertIn("missing", reason)

    def test_corrupt_heartbeat_is_not_ok(self):
        self.path.write_text("not json", encoding="utf-8")
        ok, _, reason = check_heartbeat(self.path, max_age_seconds=60, now=1000)
        self.assertFalse(ok)
        self.assertIn("unreadable", reason)

    def test_future_heartbeat_is_not_ok(self):
        write_heartbeat(self.path, now=2000)
        ok, _, reason = check_heartbeat(self.path, max_age_seconds=60, now=1000)
        self.assertFalse(ok)
        self.assertIn("future", reason)

    def test_rewrite_replaces_old_value_and_leaves_no_temp_file(self):
        write_heartbeat(self.path, now=1000)
        write_heartbeat(self.path, now=1050)
        ok, age, _ = check_heartbeat(self.path, max_age_seconds=60, now=1050)
        self.assertTrue(ok)
        self.assertEqual(age, 0)
        self.assertFalse(self.path.with_name("heartbeat.json.tmp").exists())


class KillSwitchTests(unittest.TestCase):
    def test_off_then_on_and_stays_on(self):
        with tempfile.TemporaryDirectory() as d:
            stop = Path(d) / "STOP"
            self.assertFalse(kill_switch_active(stop))
            engage_kill_switch(stop)
            self.assertTrue(kill_switch_active(stop))
            # Checking it does not clear it.
            self.assertTrue(kill_switch_active(stop))


HOLD_LOCK = textwrap.dedent("""
    import sys, time
    sys.path.insert(0, sys.argv[1])
    from bot_safety import SingleInstanceLock
    lock = SingleInstanceLock(sys.argv[2]).acquire()
    print("locked", flush=True)
    time.sleep(float(sys.argv[3]))
""")


class SingleInstanceTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "bot.lock"

    def tearDown(self):
        self.dir.cleanup()

    def start_holder(self, seconds):
        proc = subprocess.Popen(
            [sys.executable, "-c", HOLD_LOCK, str(ROOT), str(self.path), str(seconds)],
            stdout=subprocess.PIPE, text=True,
        )
        self.assertEqual(proc.stdout.readline().strip(), "locked")
        return proc

    def test_second_copy_is_refused_while_first_holds_lock(self):
        holder = self.start_holder(30)
        try:
            with self.assertRaises(AlreadyRunning):
                SingleInstanceLock(self.path).acquire()
        finally:
            holder.kill()
            holder.wait()

    def test_lock_is_released_when_holder_is_killed(self):
        holder = self.start_holder(30)
        holder.kill()  # crash, no cleanup
        holder.wait()
        deadline = time.time() + 5
        while True:
            try:
                lock = SingleInstanceLock(self.path).acquire()
                break
            except AlreadyRunning:
                if time.time() > deadline:
                    raise
                time.sleep(0.05)
        lock.release()

    def test_leftover_lock_file_does_not_block_start(self):
        self.path.write_text("12345", encoding="utf-8")
        with SingleInstanceLock(self.path):
            pass

    def test_same_process_can_reacquire_after_release(self):
        lock = SingleInstanceLock(self.path).acquire()
        lock.release()
        SingleInstanceLock(self.path).acquire().release()


class LateEntryTests(unittest.TestCase):
    def setUp(self):
        self.guard = LateEntryGuard(max_lateness_seconds=60, max_chase_fraction=0.005)

    def test_on_time_entry_is_taken_and_labelled_live(self):
        d = self.guard.decide(1000, 1010, 50.00, 50.05)
        self.assertTrue(d.take)
        self.assertEqual(d.label, "live")

    def test_late_entry_is_skipped(self):
        d = self.guard.decide(1000, 1100, 50.00, 50.00)
        self.assertFalse(d.take)
        self.assertIn("too late", d.reason)

    def test_replayed_label_is_kept_on_skips(self):
        d = self.guard.decide(1000, 1200, 50.00, 50.00, replayed=True)
        self.assertFalse(d.take)
        self.assertEqual(d.label, "replayed")

    def test_price_run_past_entry_is_skipped_for_buys(self):
        d = self.guard.decide(1000, 1005, 50.00, 50.50)
        self.assertFalse(d.take)
        self.assertIn("ran", d.reason)

    def test_price_below_entry_is_not_a_chase_for_buys(self):
        d = self.guard.decide(1000, 1005, 50.00, 49.50)
        self.assertTrue(d.take)

    def test_short_side_chase_is_a_fall_in_price(self):
        d = self.guard.decide(1000, 1005, 50.00, 49.50, side="sell")
        self.assertFalse(d.take)

    def test_decision_before_signal_is_skipped(self):
        d = self.guard.decide(1000, 990, 50.00, 50.00)
        self.assertFalse(d.take)
        self.assertIn("clocks", d.reason)


class LossLimitTests(unittest.TestCase):
    def make(self):
        return LossLimits(10_000, daily_loss_limit=200, max_open_risk=300, max_positions=2)

    def test_entry_allowed_within_limits(self):
        ok, _ = self.make().allow_entry(10_000, 0, 0, 100)
        self.assertTrue(ok)

    def test_daily_limit_blocks_new_entries(self):
        ok, reason = self.make().allow_entry(9_800, 0, 0, 100)
        self.assertFalse(ok)
        self.assertIn("daily loss", reason)

    def test_daily_limit_stays_hit_after_recovery(self):
        limits = self.make()
        self.assertFalse(limits.allow_entry(9_750, 0, 0, 100)[0])
        ok, reason = limits.allow_entry(9_990, 0, 0, 100)
        self.assertFalse(ok)
        self.assertIn("daily loss", reason)

    def test_position_cap(self):
        ok, reason = self.make().allow_entry(10_000, 2, 100, 100)
        self.assertFalse(ok)
        self.assertIn("position cap", reason)

    def test_open_risk_limit(self):
        ok, reason = self.make().allow_entry(10_000, 1, 250, 100)
        self.assertFalse(ok)
        self.assertIn("open-risk", reason)

    def test_open_risk_exactly_at_limit_is_allowed(self):
        ok, _ = self.make().allow_entry(10_000, 1, 200, 100)
        self.assertTrue(ok)


class StalePriceTests(unittest.TestCase):
    def test_fresh(self):
        self.assertFalse(price_is_stale(1000, 1005, 10))

    def test_old(self):
        self.assertTrue(price_is_stale(1000, 1011, 10))

    def test_missing(self):
        self.assertTrue(price_is_stale(None, 1000, 10))

    def test_future(self):
        self.assertTrue(price_is_stale(1100, 1000, 10))


class DemoTests(unittest.TestCase):
    def test_demo_runs_and_shows_each_guard(self):
        out = subprocess.run([sys.executable, str(ROOT / "examples" / "demo.py")],
                             capture_output=True, text=True, timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr)
        for expected in [
            "second copy refused to start",
            "would buy [live]",
            "skipped [replayed]: too late",
            "price ran",
            "price is 45s old",
            "daily loss limit hit",
            "kill switch is on",
            "outside checker: ok=False",
        ]:
            self.assertIn(expected, out.stdout)


if __name__ == "__main__":
    unittest.main()
