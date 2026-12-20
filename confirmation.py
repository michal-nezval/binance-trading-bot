"""Decide at midnight UTC which weekly leaders have support from recent trading."""
from dataclasses import dataclass
from math import isfinite
from statistics import median

RULES=("original","breadth","volume","both","flow")


def volume_ratio(volumes):
    if len(volumes)!=8 or not all(0<x<float("inf") for x in volumes):
        return 0.
    return volumes[-1]/median(volumes[:-1])


@dataclass(frozen=True)
class Evidence:
    advancing: int
    size: int
    volume_ratio: float
    taker_share: float

    def accepts(self,rule):
        broad=self.advancing*2>self.size
        volume=self.volume_ratio>1
        if rule not in RULES:
            raise ValueError(rule)
        return {"original":True,"breadth":broad,"volume":volume,
                "both":broad and volume,"flow":self.taker_share>.5}[rule]


def measure(prices,volumes,buy):
    """All pairs' last two daily closes, one pair's last eight daily turnovers
    in USDT and its latest completed day's taker buy turnover. Gaps fail closed.
    """
    if len(prices)<2 or len(volumes)!=8 or any(len(p)!=2 for p in prices):
        raise ValueError("Invalid daily window")
    if not all(0<x<float("inf") for p in prices for x in p):
        return None
    advancing=sum(int(new>old) for old,new in prices)
    if not isfinite(buy) or not 0<=buy<=volumes[-1] or volumes[-1]<=0:
        share=0.
    else:
        share=buy/volumes[-1]
    return Evidence(advancing,len(prices),volume_ratio(volumes),share)
