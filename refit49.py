"""Fit the frozen BTC timing model using trailing-stop outcomes instead of two declines."""
from functools import partial
from pathlib import Path
import json
import numpy as np
from timing45 import BTC,train,sources as original_sources,score
from trail48 import (SPEC,DATES,ASSETS,PLAN,DAY,LAST,END,TICKET,load,verify,months,stamp,utc,save_csv,
                     Account,market_days,widths,trailing,rates,digest,atomic,check,compare,lower_priority,
                     SUMMARY,TRADE,LEFT,RIGHT)
from attribution44 import SPAN,intervals
from review45 import controls
from review48 import audit

OUT = Path("reports/refit49")
NAME = "refit49"
RULES = json.loads(Path("plan49.json").read_text())


def sources():
    return {**original_sources(),**{f:digest(Path(f)) for f in
            ("refit49.py","plan49.json","trail48.py","plan48.json","replay40.py")}}


def targets(meta,t,y):
    prior = None
    j = 0
    f = np.zeros(y.shape[:2])
    g = np.zeros_like(f)
    scale = np.empty_like(f)
    _,_,buy,_ = rates("normal")
    residuals = 0
    for m in months(PLAN["history"][:7],END):
        with load(meta,"USDC",m) as block:
            bars,panel = block["bars"],block["day"]
        warm = int(prior is None)
        history = bars[96-15:] if warm else np.concatenate((prior,bars))
        w = widths(history)
        prior = bars[-15:]
        high,low,c = (history[:,BTC,k] for k in (1,2,3))
        ranges = np.maximum(high[1:],c[:-1])-np.minimum(low[1:],c[:-1])
        atr = np.lib.stride_tricks.sliding_window_view(ranges,14)[:-1].mean(1)/c[14:-1]
        atr = np.maximum(10,atr*10000).reshape(-1,96)[:,:LAST]
        for d,day in enumerate(panel[warm:]):
            check(t[j]==stamp(m+"-01")+(d+warm)*DAY,"Calendar mismatch")
            scale[j] = atr[d]
            for i in range(LAST):
                result = trailing(day,BTC,i,TICKET,width=w[d])
                if result is None:
                    check(y[j,i,BTC]==0,"Entry inconsistency")
                    continue
                f[j,i] = result[3]/TICKET
                g[j,i] = 10000*(result[6]*buy/result[3]-1.)
                residuals += int(result[5]>0)
                compare(score(f[j,i],g[j,i]),result[7]*10000/TICKET)
            j+=1
    check(j==len(t),"Missing labels")
    np.savez_compressed(OUT/"targets.npz",t=t,size=f,gross=g,scale=scale,residuals=residuals)
    return f,g


def timing(prediction,out=OUT):
    with np.load(OUT/"targets.npz",allow_pickle=False) as data:
        idx = slice(-len(DATES)-SPAN,None)
        np.testing.assert_array_equal(data["t"][idx],np.arange(LEFT-SPAN*DAY,RIGHT,DAY,dtype=np.int64))
        y = score(data["size"][idx],data["gross"][idx])
        prior,matched = controls(y,data["scale"][idx])
    actual = y[SPAN:]
    rows = []
    for period,dates in (("all",DATES>=LEFT),("2025",DATES<stamp("2026-01-01")),("2026",DATES>=stamp("2026-01-01"))):
        mask = prediction[dates,:,BTC]>0
        if not mask.any():
            rows.append([period,"no_signals",0,0,None,None,None,0])
            continue
        metrics = {"net":actual,"prior":prior,"matched":matched,"vs_prior":actual-prior,"vs_matched":actual-matched}
        daily = np.column_stack([mask.sum(axis=1),*[(val[dates]*mask).sum(axis=1) for val in metrics.values()]])
        mean,bounds,n = intervals(daily)
        rows.extend([[period,k,int(mask.sum()),int(mask.any(1).sum()),m,l,h,n]
                     for k,m,(l,h) in zip(metrics,mean,bounds.T)])
    save_csv(out/"timing.csv","period metric signals days mean_bp p025 p975 valid_draws",rows)


def replay(out=OUT,name=NAME,source_fn=sources,rules=RULES,benchmark=None):
    lower_priority()
    meta = verify()
    trained = json.loads((out/"training.json").read_text())
    check(trained["trainer"]==source_fn() and trained["scores"]==digest(out/"scores.npz"),"Changed evidence")
    results,trades,ledger = [],[],[]
    with np.load(out/"scores.npz",allow_pickle=False) as data:
        np.testing.assert_array_equal(data["t"],DATES)
        timing(data["USDC"],out)
        for q in ("USDC","USDT"):
            p = data[q]
            def accounts(excluded):
                group = {s:Account(q,s,excluded.get(s,())) for s in PLAN["scenarios"]}
                for idx,now,day,w in market_days(meta,q):
                    order = partial(trailing,width=w)
                    for a in group.values():
                        a.day(now,p[idx],day,order=order)
                return group
            original = accounts({})
            reduced = accounts({s:sorted(a.days,key=a.days.get,reverse=True)[:3] for s,a in original.items()})
            for s,a in original.items():
                r = a.summary(reduced[s])
                print(*r,flush=True)
                results.append([name,*r])
                trades.extend([[name,*row] for row in a.trades])
                ledger.extend([[q,s,utc(int(d))[:10],a.days[d],reduced[s].days[d]] for d in DATES])
    save_csv(out/"simulation.csv","model "+SUMMARY,results)
    save_csv(out/"trades.csv","model "+TRADE,trades)
    save_csv(out/"days.csv","quote scenario day net ex3",ledger)
    audit(out,{name:out})
    primary, = [r for r in results if r[1:3]==["USDC","normal"]]
    better = benchmark is None or (primary[7]>float(benchmark["net"]) and primary[8]>float(benchmark["net_2026"]))
    atomic(out/"result.json",json.dumps(dict(passed=bool(len(results)==6 and all(r[-1] for r in results) and better),
           spec=rules,exit=SPEC["exit"],labels=digest(OUT/"targets.npz"),training=trained,benchmark=benchmark),indent=2))


if __name__=="__main__":
    train(OUT,sources,RULES,btc_targets=targets)
    replay()
