"""Daily loss limit, open-risk limit and position cap.

The bot asks before every new entry. Once the daily loss limit is hit, no new
entries are allowed for the rest of the day. What to do with positions that are
already open (keep their stops, or close them) is a separate decision you
should write down in advance.
"""


class LossLimits:
    def __init__(self, start_of_day_equity, daily_loss_limit, max_open_risk, max_positions):
        """All money amounts are in the same currency.

        daily_loss_limit: positive number, the most the day may lose.
        max_open_risk:    positive number, the most that all open positions may
                          lose together if every stop is hit.
        max_positions:    whole number, the most positions open at once.
        """
        if start_of_day_equity <= 0:
            raise ValueError("start_of_day_equity must be positive")
        if daily_loss_limit <= 0 or max_open_risk <= 0 or max_positions < 1:
            raise ValueError("limits must be positive")
        self.start_of_day_equity = start_of_day_equity
        self.daily_loss_limit = daily_loss_limit
        self.max_open_risk = max_open_risk
        self.max_positions = max_positions
        self.halted = False

    def day_loss(self, equity_now):
        """Loss so far today, counting open positions at their current value."""
        return self.start_of_day_equity - equity_now

    def daily_limit_hit(self, equity_now):
        """True once the day's loss reaches the limit. Stays True for the day."""
        if self.day_loss(equity_now) >= self.daily_loss_limit:
            self.halted = True
        return self.halted

    def allow_entry(self, equity_now, open_positions, open_risk, new_trade_risk):
        """Return (allowed, reason) for one proposed new entry."""
        if self.daily_limit_hit(equity_now):
            return False, "daily loss limit hit: no new entries today"
        if open_positions >= self.max_positions:
            return False, f"position cap reached ({open_positions} of {self.max_positions})"
        if open_risk + new_trade_risk > self.max_open_risk:
            return False, "open-risk limit would be exceeded"
        return True, "ok"
