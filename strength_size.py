"""Vary only the size of the original trend trades, retaining all original dates."""
from dataclasses import replace

RULES=("fixed","half","tilt","boost")


def resize(batch,confirmed,rule):
    if rule not in RULES or not batch:
        raise ValueError("Invalid trend sizing")
    if confirmed:
        multiple=1.5 if rule in ("tilt","boost") else 1.
    else:
        multiple=.5 if rule in ("half","tilt") else 1.
    if multiple==1:
        return batch
    return [replace(o,weight=min(.35,.60/len(batch),o.weight*multiple)) for o in batch]


def variants(original,strict):
    orders,trend=original
    _,confirmed=strict
    if not set(confirmed)<=set(trend):
        raise ValueError("Strict gate must be a subset")
    return {rule:({t:resize(group,t in confirmed,rule) if t in trend else group
                   for t,group in orders.items()},trend) for rule in RULES}


def raise_confirmed(orders,trend):
    """Increase only confirmed growth positions on the strict schedule."""
    return {t:resize(group,True,"boost") if t in trend else group for t,group in orders.items()}
