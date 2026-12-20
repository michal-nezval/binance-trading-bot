"""Use a shadow position until the original rule would signal a sale."""
from pathlib import Path
import json
import numpy as np
from exit57 import (SPEC,OUT as PRIOR,order,digest,PLAN,ASSETS,lower_priority,utc,stamp,check,
                    atomic,save_csv,DAY)
from replay57 import frozen,DATES,SUMMARY,TRADE,uncertainty,verify,load,months,END,Account,read

OUT = Path("reports/wait58")
RULES = json.loads(Path("plan58.json").read_text())


def released(prefix,shadow):
    a,i,price = shadow
    # Exclude the current decision. A new trade needs a distinct earlier sell signal.
    for k in range(i+1,len(prefix)//15):
        j = k*15-1
        if prefix[j,a,3]<=price*(1-PLAN["stop"]):
            return True
        if k>=i+3 and prefix[j,a,3]<prefix[j-15,a,3]<prefix[j-30,a,3]:
            return True
    return False


class Gated(Account):
    def __init__(self,*args):
        super().__init__(*args)
        self.skipped = []

    def simulate(self,now,p,market,model):
        shadow = None
        count = len(self.skipped)
        def guarded(day,a,i,budget,scenario,mark):
            nonlocal shadow
            if shadow is not None:
                if not released(day[:i*15],shadow):
                    self.skipped.append([utc(now+i*900000),ASSETS[a],utc(now+shadow[1]*900000),ASSETS[shadow[0]]])
                    return None
                shadow = None
            result = order(day,a,i,budget,scenario,mark,usdc=self.q=="USDC",model=model)
            if result is not None and result[2]=="early":
                shadow = (a,i,day[result[0],a,0])
            return result
        super().day(now,p,market,order=guarded)
        self.missed -= len(self.skipped)-count


def main():
    lower_priority()
    check(digest(PRIOR/"training.json")==RULES["control"],"Changed model")
    meta = verify()
    models,scores,_,days = frozen()
    keys = [(m,q,s) for m,q in scores for s in PLAN["scenarios"]]
    original57 = {(r["model"],r["quote"],r["scenario"],r["day"]):float(r["account"])
                  for r in read("days.csv",PRIOR) if r["variant"]=="learned"}
    def replay(target):
        for quote in ("USDC","USDT"):
            subset = [k for k in keys if k[1]==quote]
            idx = 0
            for m in months(PLAN["start"][:7],END):
                with load(meta,quote,m) as data:
                    panel = data["day"]
                for d,day in enumerate(panel):
                    now = stamp(m+"-01")+d*DAY
                    check(now==DATES[idx],"Date mismatch")
                    for k in subset:
                        target[k].simulate(now,scores[k[:2]][idx],day,models[now])
                    idx += 1
            check(idx==len(DATES),"Incomplete calendar")
    accounts = {k:Gated(*k[1:]) for k in keys}
    replay(accounts)
    reduced = {k:Gated(*k[1:],sorted(a.days,key=a.days.get,reverse=True)[:3]) for k,a in accounts.items()}
    replay(reduced)
    OUT.mkdir(exist_ok=True,parents=True)
    results,trades,ledger,contrast,blocked = [],[],[],[],[]
    passed = {}
    for k,a in accounts.items():
        name,q,s = k
        row = a.summary(reduced[k])
        prefix = [*k,"guarded"]
        results.append([*prefix,*row[2:]])
        trades.extend([[*prefix,*r[2:]] for r in a.trades])
        blocked.extend([[*k,*r] for r in a.skipped])
        old,prior = (np.array([src[k+(utc(int(d))[:10],)] for d in DATES]) for src in (days,original57))
        active = np.array([a.days[d] for d in DATES])
        for j,d in enumerate(DATES):
            ledger.append([*k,utc(int(d))[:10],old[j],prior[j],active[j],reduced[k].days[d]])
        delta,lo,hi = uncertainty(active-old)
        contrast.append([*k,len(a.skipped),len(a.trades),old.sum(),prior.sum(),active.sum(),delta,lo,hi])
        if q=="USDC" and s=="normal":
            print(contrast[-1],row[7:10],flush=True)
            passed[name] = bool(lo>0 and all(active[p].sum()>max(old[p].sum(),prior[p].sum())
                                            for p in (slice(None),DATES>=stamp("2026-01-01"))))
    for name in passed:
        passed[name] &= all(bool(r[-1]) for r in results if r[0]==name)
    prefix = "model quote scenario "
    save_csv(OUT/"simulation.csv",prefix+"variant "+SUMMARY.split(" ",2)[2],results)
    save_csv(OUT/"trades.csv",prefix+"variant "+TRADE.split(" ",2)[2],trades)
    save_csv(OUT/"blocked.csv",prefix+"decision asset shadow_entry shadow_asset",blocked)
    save_csv(OUT/"days.csv",prefix+"day original learned account ex3",ledger)
    save_csv(OUT/"compare.csv",prefix+"blocked entries original learned account delta lo hi",contrast)
    atomic(OUT/"result.json",json.dumps(dict(spec=RULES,passed=passed,replay=digest(Path(__file__)),
           trades=digest(OUT/"trades.csv")),indent=2))


if __name__=="__main__":
    main()
