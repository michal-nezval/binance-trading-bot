"""Compare fixed BTC thresholds with moves scaled by recent daily variability."""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Strength:
    fixed: bool
    scaled: bool | None
    week: float | None = None
    month: float | None = None

    def allow(self, rule):
        if rule not in RULES:
            raise ValueError("Unknown trend rule")
        if self.scaled is None or rule=="fixed":
            return self.fixed
        if rule=="scaled":
            return self.scaled
        if rule=="either":
            return self.fixed or self.scaled
        return self.fixed and self.scaled


RULES=("fixed","scaled","either","both")


def strength(closes):
    """31 daily closes, oldest first, ending yesterday UTC. No intraday price."""
    if len(closes)!=31:
        raise ValueError("Expected 31 BTC closes")
    if any(not 0<x<math.inf for x in (closes[0],closes[-8],closes[-1])):
        raise ValueError("Missing BTC reference price")
    fixed=bool((closes[-1]-closes[-8])/closes[-8]>.05 and (closes[-1]-closes[0])/closes[0]>.10)
    if any(not 0<x<math.inf for x in closes):
        return Strength(fixed,None)
    square=math.fsum(math.log(b/a)**2 for a,b in zip(closes,closes[1:]))
    if not square:
        return Strength(fixed,False)
    week=math.log(closes[-1]/closes[-8])/math.sqrt(square*7/30)
    month=math.log(closes[-1]/closes[0])/math.sqrt(square)
    return Strength(fixed,week>1 and month>1,week,month)
