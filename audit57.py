"""Reconstruct triggers, forecasts and cash from source ZIPs for both full replays."""
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path
import json
import math
import numpy as np
from verify40 import read,compare,check,reconcile,circle,tether
from exit57 import OUT,SPEC,TICKET,ASSETS,LAST,PLAN,digest,atomic,lower_priority,save_csv
from wait58 import OUT as GATE


def minute(when):
    return int(when[11:13])*60+int(when[14:])


def triggers(series,start,px):
    closes = series[start+14:LAST*15:15]
    declines = np.diff(closes)<0
    risk = np.flatnonzero(closes<=px*(1-PLAN["stop"]))
    down = 2+np.flatnonzero(declines[1:]&declines[:-1])
    stop = min([len(closes),*(risk[:1]+1),*(down[:1]+1)])
    end = start+stop*15
    hits = np.flatnonzero(series[start+4:end-1:5]<=px*(1-SPEC["drop"]))
    return int(end),int(start+5*(hits[0]+1)) if len(hits) else None


def independent(data,a,start,first,t,price,paid,usdc):
    close = data[:t,:,3]
    prices = close[first:,a]
    r = close[-1]/close[max(t-6,0)]-1
    five = data[t-5:t,a]
    v = five[:,5]
    total = sum(v)
    history = close[start-15:start,a]
    return [a,int(usdc),t-first,paid/TICKET,1440-t,prices[-1]/price-1,max(prices)/price-1,
        min(prices)/price-1,sum(abs(np.diff(prices)))/price,prices[-1]/prices[-2]-1,r[a],
        close[-1,0]/close[first,0]-1,r[0],sum(r>0)/len(r),
        history[-1]/history[0]-1 if start else 0.,np.ptp(history)/history[-1] if start else 0.,int(not start),
        five[-1,7]/v[-1] if v[-1] else .5,math.log1p(v[-1]),sum(five[:,7])/total if total else .5,
        math.log1p(total),sum(v==0)/5,prices[-1]*sum(five[:,4])/total-1 if total else 0.]


def early_cash(r,bars,first,t,delay,share,slip,qty,spent):
    sale = t+delay
    z = bars[sale:]
    px = np.divide(z[:,5],z[:,4],out=z[:,0].copy(),where=z[:,4]>0)
    capacity = share*(z[:,5]-z[:,7])/px
    cum = np.minimum(qty,capacity.cumsum())
    end = int(np.searchsorted(cum,qty*(1.-1e-12)))
    check(end<len(cum) and sale>first and float(r["residual"])==0,"Unfinished")
    compare(sale+end,minute(r["last_attempt"]))
    proceeds = float(np.diff(np.r_[0.,cum[:end+1]])@px[:end+1])
    compare(proceeds,r["proceeds_before_costs"])
    net = proceeds*(1-slip)*(1-PLAN["fee"])-spent*(1+slip)*(1+PLAN["fee"])
    compare(net,r["net"])


def verify_month(job):
    (q,m),items = job
    panel = np.stack([(circle if q=="USDC" else tether)(a,m) for a in ASSETS],axis=1)
    out = []
    for r,before in items:
        when = r["decision"]
        a = ASSETS.index(r["asset"])
        start = minute(when)
        idx = (int(when[8:10])-1)*1440
        data = panel[idx:idx+1440]
        bars = data[:,a]
        delay,share,slip = PLAN["scenarios"][r["scenario"]]
        first = start+delay
        price = bars[first,5]/bars[first,4]
        budget = min(TICKET,before*PLAN["limit"])
        spent = min(share*bars[first,7],budget/(1+slip)/(1+PLAN["fee"]))
        qty = spent/price
        paid = spent*(1+slip)*(1+PLAN["fee"])
        compare(budget,r["budget"])
        compare(paid,r["cost"])
        compare(qty,r["qty"])
        compare(first,minute(r["entry"]))
        check(when[:10]==r["entry"][:10]==r["last_attempt"][:10],"Overnight")
        stop,t = triggers(bars[:,3],start,price)
        early = r["reason"]=="early"
        if early:
            check(t is not None,"Early sale without alert")
            early_cash(r,bars,first,t,delay,share,slip,qty,spent)
        else:
            reconcile(r,panel[:,a],before)
        if r["variant"]=="always":
            check(early==(t is not None),"Mechanical sale mismatch")
        x = independent(data,a,start,first,t,price,paid,q=="USDC") if t and r["variant"]!="always" else None
        out.append((stop,x,early))
    return out


def key(r):
    return tuple(r[k] for k in ("model","quote","scenario","variant"))


def main():
    from replay57 import frozen
    lower_priority()
    models,scores,_,_ = frozen()
    jobs = defaultdict(list)
    summaries,cash,prev,counts = {},{}, {},defaultdict(int)
    for folder in (OUT,GATE):
        check(digest(folder/"trades.csv")==json.loads((folder/"result.json").read_text())["trades"],"Changed trades")
        for r in read("simulation.csv",folder):
            summaries[key(r)] = r
        for r in read("trades.csv",folder):
            k = key(r)
            when = r["decision"]
            check(prev.get(k,"")<when,"Overlap")
            prev[k] = r["last_attempt"]
            before = cash.get(k,PLAN["initial_cash"])
            cash[k] = before+float(r["net"])
            counts[k] += 1
            d = (datetime.fromisoformat(when)-datetime(2025,1,1)).days
            p = scores[k[:2]][d,minute(when)//15]
            check(ASSETS[p.argmax()]==r["asset"] and p.max()>0,"Wrong entry")
            compare(p.max(),r["forecast_bp"])
            jobs[r["quote"],when[:7]].append((r,before))
    check(len(summaries)==54,"Missing scenario")
    for k,r in summaries.items():
        compare(counts[k],r["trades"])
        compare(cash.get(k,PLAN["initial_cash"])-PLAN["initial_cash"],r["net"])
    predictions,guards = defaultdict(list),{}
    with ProcessPoolExecutor(4,initializer=lower_priority) as pool:
        for (market,items),output in zip(jobs.items(),pool.map(verify_month,jobs.items())):
            for (r,_),(end,x,early) in zip(items,output):
                if x is not None:
                    predictions[r["decision"][:10]].append((x,early))
                if r["variant"]=="guarded" and early:
                    guards[key(r)[:3]+(r["decision"],r["asset"])] = (end,minute(r["last_attempt"]))
            print(market,len(items),flush=True)
    from market import stamp
    for d,items in predictions.items():
        x,y = zip(*items)
        forecast = models[stamp(d)].predict(np.asarray(x,dtype=np.float32),num_threads=1)
        np.testing.assert_array_equal(forecast>0,y)
    blocked = read("blocked.csv",GATE)
    for r in blocked:
        k = r["model"],r["quote"],r["scenario"],r["shadow_entry"],r["shadow_asset"]
        end,last = guards[k]
        check(k[3][:10]==r["decision"][:10] and last<minute(r["decision"])<=end,"Invalid re-entry block")
    pending = {}
    for r in read("trades.csv",GATE):
        k = key(r)[:3]
        if k in pending and pending[k][0]==r["decision"][:10]:
            check(minute(r["decision"])>pending[k][1],"Entry during shadow")
        if r["reason"]=="early":
            end,_ = guards[k+(r["decision"],r["asset"])]
            pending[k] = (r["decision"][:10],end)
    result = dict(ledgers=len(summaries),trades=sum(counts.values()),monthly_archives=len(jobs)*len(ASSETS),
        predictions=sum(map(len,predictions.values())),blocked=len(blocked))
    atomic(OUT/"audit.json",json.dumps(result,indent=2))
    print(result)


if __name__=="__main__":
    main()
