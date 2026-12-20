"""Position liquidation schedule shared by public-book paper trading and replay."""
from math import ceil


def tranche(qty, capacity, remaining_ms, steps=0, lead=0):
    """Return the requested quantity and next state. Zero lead means adaptive timing."""
    if remaining_ms <= 120_000:
        return qty, 1
    if not steps:
        if not lead:
            needed = ceil(qty / capacity) if capacity else 30
            lead = min(30, 7 + 2 * needed)
        if remaining_ms > 60_000 * lead:
            return 0., 0
        steps = 5
    return min(capacity, qty / steps), max(1, steps - 1)
