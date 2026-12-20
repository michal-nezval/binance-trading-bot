"""Ex post ceilings only. No hindsight data is imported by model or execution code."""
from pathlib import Path
from bisect import bisect_right
import json
import numpy as np
from branches74 import (DATES,ASSETS,PLAN,load,eligible,fill,compare,check,save_csv,read,utc,
                        stamp,rates,digest,atomic,lower_priority)
from continuation75 import simulate,OUT as PARENT
from tape71 import TICKET

OUT = Path("reports/ceiling77")
SPEC = json.loads(Path("plan77.json").read_text())


def schedule(starts,last,net):
    n = len(starts)
    if not (n==len(last)==len(net) and all(t<k for t,k in zip(starts,starts[1:]))
            and all(a<=b for a,b in zip(starts,last))):
        raise ValueError("Invalid timeline")
    values = np.zeros(n+1)
    choices = {}
    for i in reversed(range(n)):
        j = bisect_right(starts,last[i])
        values[i] = values[i+1]
        if net[i]+values[j]>values[i]:
            values[i] = net[i]+values[j]
            choices[i] = j
    result = []
    i = 0
    while i<n:
        if i in choices:
            result.append(i)
            i = choices[i]
        else:
            i += 1
    return result,values[0]


def upper(starts,entries,earliest,highs,factor):
    # Work backwards. The next proposal limits the last usable sale minute.
    n = len(starts)
    thresholds = np.array([*starts,1440],dtype=int)
    value = np.zeros(n+1)
    for i in reversed(range(n)):
        value[i] = value[i+1]
        if entries[i]<=0:
            continue
        prefix = np.maximum.accumulate(highs[i][earliest[i]:])
        j = np.flatnonzero(thresholds>earliest[i])
        check(len(j) and j[0]>i,"Premature next signal")
        price = prefix[thresholds[j]-1-earliest[i]]
        gain = TICKET*np.maximum(price*factor/entries[i]-1.,0.)
        value[i] = max(value[i],float(np.max(gain+value[j])))
    return value[0]


def forward(starts,entries,earliest,highs,factor):
    # Track best liquidated cash at the end of each minute. A decision at m
    # can use realized cash only through m-1. Retain the option of never buying.
    money = np.zeros(1440)
    for start,low,first,px in zip(starts,entries,earliest,highs,strict=True):
        if low<=0:
            continue
        cash = money[start-1] if start else 0.
        sale = cash+TICKET*(px[first:]*factor/low-1.)
        money[first:] = np.maximum(money[first:],np.maximum.accumulate(sale))
    return money[-1]


def day_bounds(day,signals,times,cache,method):
    delay,_,buy,sell = rates("normal")
    starts,last,net,entries,first,highs,assets = [],[],[],[],[],[],[]
    for slot in np.flatnonzero(signals.max(1)>0):
        i = int(slot)
        a = int(signals[i].argmax())
        raw = cache[day,a][1]
        minute = times[i]+delay
        trade = fill(cache,day,method,a,i,TICKET,"normal")
        starts.append(15*i)
        assets.append(a)
        entries.append(raw[minute,2] if raw[minute,6]>0 else 0.)
        first.append(15*(i+1)+delay)
        highs.append(np.where(raw[:,6]>0,raw[:,1],0.))
        if trade is None:
            last.append(minute)
            net.append(0.)
        else:
            check(trade[0]==minute and trade[1]>=first[-1] and trade[3]<=TICKET and not trade[5],"Invalid execution")
            last.append(trade[1])
            net.append(trade[7])
    selected,fixed = schedule(starts,last,net)
    compare(fixed,sum(net[k] for k in selected))
    chosen = np.zeros_like(signals)
    for k in selected:
        idx,a = starts[k]//15,assets[k]
        chosen[idx,a] = signals[idx,a]
    limits = []
    for factor in (sell/buy,1.):
        best = upper(starts,entries,first,highs,factor)
        compare(best,forward(starts,entries,first,highs,factor))
        limits.append(best)
    check(fixed<=limits[0]+1e-8 and limits[0]<=limits[1]+1e-8,"Optimistic bound exceeded")
    return chosen,[len(starts),len(selected),fixed,*limits]


def main():
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    p,cache = load()
    table,summary,rolling = [],[],[]
    prior = read("days.csv",PARENT)
    for method in ("market","up"):
        signals,times = eligible(p,cache,method,"normal")
        chosen = np.zeros_like(signals)
        daily = []
        for d,day in enumerate(DATES):
            ids = np.flatnonzero(signals[d].max(1)>0)
            clock = {int(i):times[d,i] for i in ids}
            chosen[d],values = day_bounds(int(day),signals[d],clock,cache,method)
            daily.append(values)
        account = simulate(method,"normal",chosen,cache)
        check(not account.halt,"Risk halt in hindsight illustration")
        actual = np.array([r[2] for r in daily])
        np.testing.assert_allclose(actual,list(account.days.values()),atol=1e-8,rtol=0.)
        matrix = np.asarray(daily)
        for r in prior:
            if r["method"]==method and r["scenario"]=="normal":
                d = np.searchsorted(DATES,stamp(r["day"]))
                check(float(r["net"])<=matrix[d,3]+1e-8,"Observed return above bound")
        for day,row in zip(DATES,daily,strict=True):
            table.append([method,utc(int(day))[:10],*row])
        for period,ix in (("2025",DATES<stamp("2026-01-01")),("2026-01_to_11",DATES>=stamp("2026-01-01")),
                          ("all",np.ones(len(DATES),dtype=bool))):
            sub = matrix[ix]
            summary.append([method,period,len(sub),int((sub[:,0]>0).sum()),*sub.sum(0)])
            print(*summary[-1])
        sums = np.vstack((np.zeros(matrix.shape[1]),matrix.cumsum(0)))
        windows = sums[365:]-sums[:-365]
        for i,k in enumerate(("fixed","best_prices","free"),2):
            a = int(windows[:,i].argmax())
            rolling.append([method,k,utc(int(DATES[a]))[:10],utc(int(DATES[a+364]))[:10],windows[a,i]])
    cols = " proposals selected fixed best_prices free"
    save_csv(OUT/"days.csv","method day"+cols,table)
    save_csv(OUT/"summary.csv","method period days active_days"+cols,summary)
    save_csv(OUT/"rolling.csv","method mode start end maximum",rolling)
    atomic(OUT/"result.json",json.dumps(dict(spec=SPEC,code=digest(Path(__file__)),forward_confirmed=True,
           parent=digest(PARENT/"result.json"),summary=digest(OUT/"summary.csv")),indent=2))


if __name__=="__main__":
    main()
