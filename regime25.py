"""BTC hourly direction confirmed by breadth. No thresholds fitted to the replay."""
from dataclasses import dataclass
import csv
import math

from archive25 import DATE
from market import STEP,stamp,utc,parse
from regime25_archive import december
from spot_archive import read_month
from ws_paper import ASSETS,MIN

STATES=('down','side','up')


@dataclass(frozen=True)
class State:
    boundary:int
    btc:float
    rising:int
    falling:int
    regime:str


def classify(boundary,before,after):
    if boundary%STEP or set(before)!=set(ASSETS) or set(after)!=set(ASSETS):
        raise ValueError('Missing assets or unaligned boundary')
    if any(not 0<x<math.inf for m in (before,after) for x in m.values()):
        raise ValueError('Invalid price')
    rising=sum(after[a]>before[a] for a in ASSETS)
    falling=sum(after[a]<before[a] for a in ASSETS)
    change=(after['BTC']-before['BTC'])/before['BTC']
    if after['BTC']>=before['BTC']*1.004 and rising>=6:
        regime='up'
    elif after['BTC']<=before['BTC']*.996 and falling>=6:
        regime='down'
    else:
        regime='side'
    return State(boundary,change,rising,falling,regime)


def asof(states,t):
    # Allow a full minute for finalized candles to arrive.
    return states[(t-MIN)//STEP*STEP]


def candles(asset,day):
    start=stamp(day)
    if not day.endswith('-01'):
        raise ValueError('Expected first day')
    previous=read_month(asset,utc(start-STEP)[:7])[-5:]
    if day==DATE:
        raw=list(csv.reader(december(asset).splitlines()))
        for row in raw:
            row[0],row[6]=int(row[0])//1000,int(row[6])//1000
        current=parse(raw,start)
    else:
        current=read_month(asset,day[:7])[:96]
    closes={b.t+STEP:b.close for b in previous+current}
    if set(closes)!=set(range(start-4*STEP,start+97*STEP,STEP)):
        raise ValueError('Incomplete close history')
    return closes


def day_states(day):
    start=stamp(day)
    data={a:candles(a,day) for a in ASSETS}
    def at(t):
        return {a:s[t] for a,s in data.items()}
    return {t:classify(t,at(t-4*STEP),at(t)) for t in range(start,start+96*STEP,STEP)}
