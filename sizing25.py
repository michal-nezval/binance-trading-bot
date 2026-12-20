"""Size at signal time from 14 completed one-minute bid returns."""
import math
from ws_paper import LIMIT,MIN

ARMS=("full","fixed","adaptive")
TARGET=.008


def volatility(prices):
    if len(prices)!=15 or any(not math.isfinite(p) or p<=0 for p in prices):
        raise ValueError("Expected 15 positive prices")
    return math.sqrt(math.fsum(math.log(b/a)**2 for a,b in zip(prices,prices[1:])))


def points(history,t):
    """Use the last known bid at or before each boundary, never the nearest future bid."""
    data=iter(reversed(history))
    sample=next(data,None)
    if sample is None or sample[0]!=t:
        raise ValueError("Signal timestamp differs from latest quote")
    result=[]
    for boundary in range(t,t-15*MIN,-MIN):
        while sample is not None and sample[0]>boundary:
            sample=next(data,None)
        if sample is None or sample[0]<boundary-15000:
            raise ValueError("Incomplete bid history")
        result.append(sample[:2])
    return result[::-1]


def fraction(arm,vol):
    if not math.isfinite(vol) or vol<0 or arm not in ARMS:
        raise ValueError("Invalid sizing input")
    if arm=="fixed":
        return LIMIT*.75
    return LIMIT if arm=="full" or vol<=TARGET else LIMIT*(TARGET/vol)
