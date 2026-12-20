"""Indicators on the most recent 240 completed quarter hours, including the signal close."""
import math
from dataclasses import dataclass
from statistics import pstdev

WINDOW=240
RULES=("original","ema","rsi","macd","bands")


def ema(series,period):
    if period<1 or len(series)<period:
        raise ValueError("Insufficient EMA history")
    values=[math.fsum(series[:period])/period]
    alpha=2/(period+1)
    for x in series[period:]:
        values.append(values[-1]+alpha*(x-values[-1]))
    return values


def rsi(series,period=14):
    if period<1 or len(series)<=period:
        raise ValueError("Insufficient RSI history")
    diffs=[b-a for a,b in zip(series,series[1:])]
    up=math.fsum(max(x,0.) for x in diffs[:period])/period
    down=math.fsum(max(-x,0.) for x in diffs[:period])/period
    for x in diffs[period:]:
        up+=(max(x,0.)-up)/period
        down+=(max(-x,0.)-down)/period
    return 100*(up/(up+down)) if up+down else 50.


def rsi_weight(value,trend,count):
    """Reserve independent risk slots at the signal. Unused cash stays in the account."""
    if not isinstance(count,int) or count<1 or not 0<=value<=100:
        raise ValueError("Invalid RSI or number of targets")
    if trend:
        limit=.20 if value>50 else .10
    else:
        limit=.35 if value<30 else .10
    return min(.60/count,limit)


def guarded_budget(cash,weight,capacity,buy_cost):
    """Only permit larger slots if five minutes at 0.5% of estimated volume suffice.

    The historical cap is at most 1% of a lower-quartile 15m turnover. A sixth
    of that is at most 0.5% of five minutes, assuming uniform turnover.
    """
    if not (0<=weight<=.35 and 0<=cash<math.inf and 0<=capacity<math.inf and 1<=buy_cost<2):
        raise ValueError("Invalid allocation input")
    return min(weight*cash,max(.20*cash,capacity*buy_cost/6))


@dataclass(frozen=True)
class Indicators:
    close: float
    ema20: float
    ema50: float
    rsi14: float
    macd: float
    signal: float
    lower: float
    upper: float

    def accept(self,rule,trend):
        if rule=="original":
            return True
        if rule=="ema":
            return self.ema20>self.ema50
        if rule=="rsi":
            return self.rsi14>50 if trend else self.rsi14<30
        if rule=="macd":
            return self.macd>self.signal
        if rule=="bands":
            return self.close>self.upper if trend else self.close<self.lower
        raise ValueError(rule)


def snapshot(closes):
    x=list(map(float,closes[-WINDOW:]))
    if len(x)!=WINDOW or not all(0<v<math.inf for v in x):
        raise ValueError("Require 240 completed candles")
    slow=ema(x,26)
    fast=ema(x,12)[-len(slow):]
    line=[a-b for a,b in zip(fast,slow)]
    mean=math.fsum(x[-20:])/20
    width=2*pstdev(x[-20:])
    return Indicators(x[-1],ema(x,20)[-1],ema(x,50)[-1],rsi(x),
                      line[-1],ema(line,9)[-1],mean-width,mean+width)
