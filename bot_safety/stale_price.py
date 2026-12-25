"""Stale-price check: do not act on a price that stopped updating.

A data feed can stop sending new prices for one symbol while everything else
looks normal. If the newest price is older than you allow, treat it as missing.
"""


def price_is_stale(price_time, now, max_age_seconds):
    """True if the price is older than *max_age_seconds*, missing, or from the future."""
    if price_time is None:
        return True
    age = now - price_time
    if age < -5:
        return True  # timestamp ahead of the clock: do not trust it
    return age > max_age_seconds
