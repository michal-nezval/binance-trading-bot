"""Compare committing to an order and staying available. Simulated spot only."""
from pathlib import Path
import json
import numpy as np
from timing70 import (OUT,SPEC,DATES,ASSETS,LAST,verify,sources,lower_priority,save_csv,
                      atomic,digest,utc,check)
from intraday40 import PLAN,DAY,END,months,stamp,execute,TICKET
from replay40 import Account,load
from verify40 import read,compare

ARMS = ("now","later","choose","recheck")
SUMMARY = "quote scenario days trades wins trades_2026 net net_2026 ex3 dd_pct missed partial unfinished halt reduced_halt excluded passed"
TRADE = "quote scenario decision entry last_attempt asset forecast_bp reason budget cost qty residual proceeds_before_costs net"


def signals():
    training = json.loads((OUT/"training.json").read_text())
    check(training["sources"]==sources() and training["scores"]==digest(OUT/"advantages.npz"),"Changed training")
    scores = {}
    for model,h in SPEC["controls"].items():
        path = Path("reports")/model/"scores.npz"
        check(digest(path)==h,"Changed baseline")
        with np.load(path,allow_pickle=False) as data:
            np.testing.assert_array_equal(data["t"],DATES)
            for q in ("USDC","USDT"):
                scores[model,q] = data[q]
    with np.load(OUT/"advantages.npz",allow_pickle=False) as data:
        np.testing.assert_array_equal(data["t"],DATES)
        delta = {q:data[q] for q in ("USDC","USDT")}
    for x in (*scores.values(),*delta.values()):
        check(x.shape==(len(DATES),LAST,len(ASSETS)) and np.isfinite(x).all(),"Invalid score matrix")
    return scores,delta


def action(arm,adv,i):
    if arm not in ARMS or not np.isfinite(adv) or not 0<=i<LAST:
        raise ValueError("Invalid timing request")
    if arm=="now" or (arm!="later" and adv>0):
        return "buy"
    if arm=="recheck":
        return "skip"
    return "delay" if i+1<LAST else "expire"


class Portfolio(Account):
    def __init__(self,q,s,arm,excluded=()):
        super().__init__(q,s,excluded)
        self.arm = arm
        self.log = []
        self.fixed = []

    def step(self,now,p,delta,market):
        pending = -1
        nonorders = 0
        def place(day,a,i,budget,scenario,mark):
            nonlocal pending,nonorders
            if i<=pending:
                # The earlier order owns that slot even if it found no liquidity.
                nonorders += 1
                return None
            adv = float(delta[i,a])
            act = action(self.arm,adv,i)
            decision = utc(now+i*900000)
            if self.arm=="now" and self.q=="USDC" and scenario=="normal" and not self.excluded:
                choice = []
                for j in (i,i+1):
                    trade = execute(day,a,j,budget,scenario) if j<LAST else None
                    choice.append(0. if trade is None else trade[7])
                self.fixed.append([decision,ASSETS[a],budget,adv,*choice,choice[int(adv<=0)]])
            if act in ("skip","expire"):
                self.log.append([decision,ASSETS[a],adv,act,"",0])
                nonorders += 1
                return None
            j = i+int(act=="delay")
            pending = j
            result = execute(day,a,j,budget,scenario,mark)
            self.log.append([decision,ASSETS[a],adv,act,utc(now+j*900000),int(result is not None)])
            return result
        self.day(now,p,market,order=place)
        self.missed -= nonorders


def run(scores,delta,exclusions=None):
    meta = verify()
    accounts = {}
    for q in ("USDC","USDT"):
        group = {}
        for model in SPEC["controls"]:
            for arm in ARMS:
                for s in PLAN["scenarios"]:
                    k = model,arm,q,s
                    group[k] = Portfolio(q,s,arm,() if exclusions is None else exclusions[k])
        d = 0
        for month in months(PLAN["start"][:7],END):
            with load(meta,q,month) as f:
                panel = f["day"]
            for ix,day in enumerate(panel):
                now = stamp(month+"-01")+ix*DAY
                check(now==DATES[d],"Unaligned market")
                for k,account in group.items():
                    account.step(now,scores[k[0],q][d],delta[q][d],day)
                d += 1
        check(d==len(DATES),"Incomplete calendar")
        accounts.update(group)
    return accounts


def baseline(model,summary,orders):
    folder = Path("reports")/model
    expected, = [r for r in read("simulation.csv",folder) if [r["quote"],r["scenario"]]==summary[:2]]
    for k,v in zip(SUMMARY.split(),summary,strict=True):
        if isinstance(v,str):
            check(expected[k]==v,"Baseline text mismatch")
        else:
            compare(expected[k],v)
    rows = [r for r in read("trades.csv",folder) if [r["quote"],r["scenario"]]==summary[:2]]
    for old,new in zip(rows,orders,strict=True):
        for k,v in zip(TRADE.split(),new,strict=True):
            if isinstance(v,str):
                check(old[k]==v,"Baseline trade mismatch")
            else:
                compare(old[k],v)


def main():
    lower_priority()
    forecasts,delta = signals()
    full = run(forecasts,delta)
    excluded = {k:sorted(a.days,key=a.days.get,reverse=True)[:3] for k,a in full.items()}
    reduced = run(forecasts,delta,excluded)
    summaries,trades,logs,fixed,days = [],[],[],[],[]
    for k,a in full.items():
        model,arm,q,s = k
        row = a.summary(reduced[k])
        if arm=="now":
            baseline(model,row,a.trades)
        if q=="USDC" and s=="normal":
            print(model,arm,*row[2:10],flush=True)
        summaries.append([model,arm,*row])
        trades.extend([model,arm,*r] for r in a.trades)
        logs.extend([*k,*r] for r in a.log)
        fixed.extend([model,*r] for r in a.fixed)
        days.extend([*k,utc(d)[:10],v,reduced[k].days[d]] for d,v in a.days.items())
    save_csv(OUT/"simulation.csv","model arm "+SUMMARY,summaries)
    save_csv(OUT/"trades.csv","model arm "+TRADE,trades)
    save_csv(OUT/"decisions.csv","model arm quote scenario decision asset advantage_bp action scheduled filled",logs)
    save_csv(OUT/"fixed.csv","model decision asset budget advantage_bp now later choose",fixed)
    save_csv(OUT/"days.csv","model arm quote scenario day net replay_ex3",days)
    hashes = {p:digest(OUT/p) for p in ("simulation.csv","trades.csv","decisions.csv","fixed.csv","days.csv","training.json")}
    atomic(OUT/"replay.json",json.dumps(dict(files=hashes,code=digest(Path(__file__)),baselines=True),indent=2))


if __name__=="__main__":
    main()
