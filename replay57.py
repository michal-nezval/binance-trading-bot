"""Pair original trades, then independently replay each whole account."""
from collections import defaultdict
from functools import partial
from pathlib import Path
import json
import numpy as np
from exit57 import (SPEC,OUT,order,digest,execute,PLAN,ASSETS,lower_priority,utc,stamp,check,
                    atomic,save_csv,DAY)
from train57 import version,folds
from trail48 import DATES,SUMMARY,TRADE,uncertainty
from walk40 import verify,load,months,END
from replay40 import Account
from verify40 import read,compare

VARIANTS = ("always","learned")
PREFIX = "model quote scenario variant "


def frozen():
    import lightgbm as lgb
    meta = json.loads((OUT/"training.json").read_text())
    check(meta["version"]==version(),"Stale training")
    models,scores,buys,days = {},{},defaultdict(list),{}
    for m,start,stop in folds():
        path = OUT/f"model-{m}.txt"
        check(digest(path)==meta["models"][m],"Changed exit model")
        model = lgb.Booster(model_file=str(path))
        for d in DATES[(DATES>=start)&(DATES<stop)]:
            models[int(d)] = model
    for name,(sha,ledger) in SPEC["models"].items():
        folder = Path("reports")/name
        check(digest(folder/"scores.npz")==sha and digest(folder/"trades.csv")==ledger,"Changed control")
        with np.load(folder/"scores.npz",allow_pickle=False) as data:
            np.testing.assert_array_equal(data["t"],DATES)
            for q in ("USDC","USDT"):
                scores[name,q] = data[q]
        for r in read("trades.csv",folder):
            buys[name,r["quote"],r["scenario"],r["decision"][:10]].append(r)
        for r in read("days.csv",folder):
            days[name,r["quote"],r["scenario"],r["day"]] = float(r["net"])
    return models,scores,buys,days


def paired(day,run,r):
    a = ASSETS.index(r["asset"])
    i = int(r["decision"][11:13])*4+int(r["decision"][14:])//15
    args = day,a,i,float(r["budget"]),r["scenario"]
    old = execute(*args)
    log = []
    new = run(*args,log=log)
    for trade in (old,new):
        compare(trade[3],r["cost"])
        compare(trade[4],r["qty"])
    compare(old[7],r["net"])
    check(old[2]==r["reason"],"Control trigger mismatch")
    t,pred = log[0] if log else (None,None)
    return [r["decision"],r["asset"],old[2],new[2],t,pred,old[7],new[7],new[7]-old[7],new[5]]


def main():
    lower_priority()
    meta = verify()
    models,scores,buys,days = frozen()
    keys = [(m,q,s,v) for m,q in scores for s in PLAN["scenarios"] for v in VARIANTS]
    accounts = {k:Account(k[1],k[2]) for k in keys}
    fixed = defaultdict(list)
    def replay(target,match):
        for quote in ("USDC","USDT"):
            subset = [k for k in keys if k[1]==quote]
            idx = 0
            for m in months(PLAN["start"][:7],END):
                with load(meta,quote,m) as data:
                    panel = data["day"]
                for d,day in enumerate(panel):
                    now = stamp(m+"-01")+d*DAY
                    check(now==DATES[idx],"Date mismatch")
                    date = utc(now)[:10]
                    for k in subset:
                        name,q,s,v = k
                        run = partial(order,usdc=q=="USDC",model=models[now] if v=="learned" else None)
                        if match:
                            for r in buys.get((name,q,s,date),()):
                                fixed[k].append(paired(day,run,r))
                        target[k].day(now,scores[name,q][idx],day,order=run)
                    idx += 1
            check(idx==len(DATES),"Incomplete calendar")
    replay(accounts,True)
    reduced = {k:Account(k[1],k[2],sorted(a.days,key=a.days.get,reverse=True)[:3]) for k,a in accounts.items()}
    replay(reduced,False)
    results,trades,ledger,contrast = [],[],[],[]
    passed = {}
    for k in keys:
        name,q,s,v = k
        a = accounts[k]
        row = a.summary(reduced[k])
        results.append([*k,*row[2:]])
        trades.extend([[*k,*r[2:]] for r in a.trades])
        original = np.array([days[name,q,s,utc(int(d))[:10]] for d in DATES])
        matched = np.zeros(len(DATES))
        before = np.zeros(len(DATES))
        for r in fixed[k]:
            j = (stamp(r[0][:10])-int(DATES[0]))//DAY
            matched[j] += r[7]
            before[j] += r[6]
        np.testing.assert_allclose(before,original,atol=1e-7,rtol=0.)
        active = np.array([a.days[d] for d in DATES])
        recent = DATES>=stamp("2026-01-01")
        for j,d in enumerate(DATES):
            ledger.append([*k,utc(int(d))[:10],original[j],matched[j],active[j],reduced[k].days[d]])
        common = set((r[0],r[1]) for r in fixed[k]) & {(r[2],r[5]) for r in a.trades}
        early = [r for r in fixed[k] if r[3]=="early"]
        pred_delta,lo,hi = uncertainty(active-original)
        contrast.append([*k,len(fixed[k]),len(a.trades),len(common),original.sum(),matched.sum(),active.sum(),
            sum(r[4] is not None for r in fixed[k]),len(early),sum(r[8]>0 for r in early),
            sum(r[8]<0 for r in early),sum(r[6]>0>=r[7] for r in early),sum(r[6]<=0<r[7] for r in early),
            sum(r[8] for r in early if r[2]=="risk"),sum(r[8] for r in early if r[6]>0),
            *uncertainty(matched-original),pred_delta,lo,hi])
        if q=="USDC" and s=="normal":
            print(contrast[-1],flush=True)
            if v=="learned":
                simple = np.array([accounts[name,q,s,"always"].days[d] for d in DATES])
                passed[name] = bool(lo>0 and all(active[p].sum()>max(original[p].sum(),simple[p].sum())
                                                for p in (slice(None),recent)))
    for name in passed:
        passed[name] &= all(bool(r[-1]) for r in results if r[0]==name and r[3]=="learned")
    save_csv(OUT/"simulation.csv",PREFIX+SUMMARY.split(" ",2)[2],results)
    save_csv(OUT/"trades.csv",PREFIX+TRADE.split(" ",2)[2],trades)
    save_csv(OUT/"fixed.csv",PREFIX+"decision asset old_reason reason minute predicted_bp old_net net delta residual",
             ([*k,*r] for k in keys for r in fixed[k]))
    save_csv(OUT/"days.csv",PREFIX+"day original fixed account ex3",ledger)
    save_csv(OUT/"compare.csv",PREFIX+"old_entries entries common original fixed account alerts early better worse lost_wins saved risk_delta winner_delta fixed_delta fixed_lo fixed_hi account_delta account_lo account_hi",contrast)
    atomic(OUT/"result.json",json.dumps(dict(passed=passed,training=digest(OUT/"training.json"),
           replay=digest(Path(__file__)),trades=digest(OUT/"trades.csv")),indent=2))


if __name__=="__main__":
    main()
