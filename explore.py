"""Exploratory screen. Uses one funded sleeve per pair and resets weights daily."""
import argparse
import numpy as np
from spot_archive import ASSETS, months, read_month
from market import STEP, stamp
from engine import Costs


def load(start, end):
    t0 = stamp(start+"-01")
    series = np.full((len(ASSETS), (stamp(end+"-01")-t0)//STEP, 4), np.nan)
    for j, a in enumerate(ASSETS):
        for m in months(start, end):
            for b in read_month(a, m):
                series[j, (b.t-t0)//STEP] = (b.open, b.high, b.low, b.close)
    return series.transpose(2, 0, 1)


def events(ohlc, drop, duration, *, fee=Costs(), stop=0., penetration=.001,
           delay=False, daily_limit=1):
    op, hi, lo, cl = ohlc
    ref = np.roll(cl, 1, axis=1)
    limit = ref * (1-drop)
    valid = lo <= limit * (1-penetration)
    valid[:, 0] = False
    valid[:, np.arange(op.shape[1])%96 >= 92] = False
    for a, symbol in enumerate(ASSETS):
        next_bar = 0
        count = 0
        day = -1
        for i in np.flatnonzero(valid[a]):
            if i < next_bar:
                continue
            if day != i//96:
                day, count = i//96, 0
            if count >= daily_limit:
                continue
            count += 1
            j = min(i+duration, (day+1)*96-1)
            px = limit[a,i]
            sell = op[a,j]
            if delay:
                sell = op[a,min(j+1,(day+1)*96-1)]
            if stop:
                floor = px*(1-stop)
                hits = np.flatnonzero(lo[a,i:j]<floor)
                if len(hits):
                    j = i + hits[0]
                    sell = min(floor, op[a,j])
            yield a, i, j, sell*fee.sell/(px*fee.buy)-1
            next_bar = j+4


def returns(ohlc, *args, **kwargs):
    daily = np.zeros((len(ASSETS), ohlc.shape[-1]//96))
    count = 0
    for a, i, j, ret in events(ohlc, *args, **kwargs):
        daily[a,i//96] += ret
        count += 1
    return daily, count


def summary(daily):
    curve = np.cumprod(np.r_[1, 1+daily])
    return np.array([curve[-1]-1, np.max(1-curve/np.maximum.accumulate(curve)),
                     daily.min(), daily.max(), daily.sum()-np.sort(daily)[-3:].sum()])


def screen(start, end):
    ohlc = load(start, end)
    print(start, end, len(ASSETS), ohlc.shape[-1]//96, "days")
    print("drop   hold  trades    net    DD   worst   best  sum ex3    per asset (%)")
    for threshold in (.015,.025,.04,.06,.08):
        for n in (1,4,12):
            pnl, count = returns(ohlc,threshold,n)
            metrics = summary(pnl.mean(0))
            print(f"{threshold:.3f} {n:5} {count:6}", *(f"{v:6.1%}" for v in metrics),
                  np.round(100*pnl.sum(1)).astype(int))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("start")
    p.add_argument("end")
    args = p.parse_args()
    screen(args.start, args.end)
