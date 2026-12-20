"""Portfolio simulation of the frozen size decision, with recovery and coverage controls."""
from pathlib import Path
import json
import numpy as np
from train89 import (OUT,SPEC,ARMS,ASSETS,DATES,choose,lower_priority,digest,utc,stamp,check,save_csv,atomic)
from bench80 import PLAN,TRADE,panels,execute,intervals,compare
from analog82 import parent

CASH = PLAN["initial_cash"]
RECENT = DATES>=stamp("2026-01-01")


def signals():
    meta = json.loads((OUT/"training.json").read_text())
    check(meta["spec"]==SPEC and meta["code"]==digest(Path("train89.py")),"Stale trainer")
    for label,file in (("models","models.csv"),("sha","predictions.npz"),("inputs","data.json")):
        check(digest(OUT/file)==meta[label],"Changed training evidence")
    with np.load(OUT/"predictions.npz",allow_pickle=False) as data:
        np.testing.assert_array_equal(data["t"],DATES)
        p = {arm:choose(data["flow" if arm=="flow125" else arm],arm=="flow125") for arm in ARMS}
    old = parent()["single"].max((1,2))>0
    check(old.sum()==39,"Unexpected historical active days")
    return p,old


class Portfolio:
    def __init__(self,scenario,excluded=(),protected=True):
        self.scenario = scenario
        self.excluded = set(excluded)
        self.protected = protected
        self.cash = self.peak = float(CASH)
        self.net = np.zeros(len(DATES))
        self.dd = 0.
        self.halt = ""
        self.missed = self.partial = self.unfinished = 0
        self.orders = []

    def day(self,d,market,choices):
        if self.halt or d in self.excluded:
            return
        p,sizes = choices
        at = int(DATES[d])
        before = self.cash
        last = -1
        for i,a in np.argwhere(p[d]>0):
            i,a = int(i),int(a)
            if last>=15*i:
                continue
            ticket = int(sizes[d,i,a])
            budget = min(ticket,self.cash*(ticket/CASH))
            check(ticket in (125,1000) and 0<budget<=self.cash,"Invalid allocation")
            fill = execute(market,a,i,budget,self.scenario)
            if fill is None:
                self.missed += 1
                continue
            first,last,reason,paid,qty,left,value,net,marks = fill
            check(15*i<first<last<1440 and paid<=budget and 0<=left<=qty,"Invalid trade")
            self.partial += int(paid<budget-1e-8)
            self.unfinished += int(left>0)
            self.orders.append([ticket,"USDC",self.scenario,utc(at+i*900000),utc(at+first*60000),
                                utc(at+last*60000),ASSETS[a],p[d,i,a],reason,budget,paid,qty,left,value,net])
            equity = self.cash+np.asarray(marks)
            peak = np.maximum.accumulate(np.r_[self.peak,equity])[1:]
            self.dd = max(self.dd,float((1-equity/peak).max()))
            self.peak = float(peak[-1])
            self.cash += net
            if left>0 or self.protected and self.dd>=.02:
                self.halt = ("inventory" if left else "drawdown")+" "+utc(at+last*60000)
                break
        self.net[d] = self.cash-before

    def totals(self):
        compare(self.net.sum(),sum(r[-1] for r in self.orders))
        return [len({r[3][:10] for r in self.orders}),len(self.orders),sum(r[0]==1000 for r in self.orders),
                sum(r[-1]>0 for r in self.orders),self.net.sum(),self.net[~RECENT].sum(),self.net[RECENT].sum(),
                self.dd*100,self.missed,self.partial,self.unfinished,self.halt]


def repeat(p,accounts):
    for d,_,day in panels("USDC"):
        for (arm,s,kind),acc in accounts.items():
            acc.day(d,day,p[arm])


def main():
    lower_priority()
    p,old = signals()
    normal,removed = {},{}
    proposals = []
    for arm,(scores,sizes) in p.items():
        for d,i,a in np.argwhere(scores>0):
            proposals.append([arm,utc(int(DATES[d]+i*900000)),ASSETS[a],sizes[d,i,a],scores[d,i,a],int(old[d])])
        for s in PLAN["scenarios"]:
            normal[arm,s,"guard"] = Portfolio(s)
            normal[arm,s,"stress"] = Portfolio(s,protected=False)
            normal[arm,s,"outside"] = Portfolio(s,np.flatnonzero(old))
    repeat(p,normal)
    for (arm,s,k),acc in normal.items():
        if k!="outside":
            removed[arm,s,k] = Portfolio(s,np.argsort(-acc.net,kind="stable")[:3],acc.protected)
    repeat(p,removed)
    summary,orders,ledger,stats = [],[],[],[]
    for (arm,s,k),acc in normal.items():
        totals = acc.totals()
        reduced = removed.get((arm,s,k))
        ex3 = reduced.net.sum() if reduced is not None else None
        passed = k=="guard" and not acc.halt and not reduced.halt and totals[0]>=100 and min(
            ex3,totals[4],totals[6],acc.net[~old].sum(),normal[arm,s,"outside"].net.sum())>0 and not normal[arm,s,"outside"].halt
        summary.append([arm,k,s,*totals,acc.net[~old].sum(),ex3,reduced.halt if reduced else "",int(passed)])
        if s=="normal":
            print(*summary[-1],flush=True)
        orders.extend([arm,k,*r] for r in acc.orders)
        ledger.extend([arm,k,s,utc(int(t))[:10],int(old[d]),acc.net[d],reduced.net[d] if reduced else None]
                      for d,t in enumerate(DATES))
        if k=="guard":
            net = acc.net
            diff = net-normal["base",s,k].net
            _,ci,n = intervals(np.column_stack((np.ones(len(net)),net,diff)))
            for j,(label,v) in enumerate((("net",net),("vs_base",diff))):
                stats.append([arm,s,label,v.sum(),v[RECENT].sum(),*(len(net)*ci[:,j]),n])
    save_csv(OUT/"simulation.csv","arm mode scenario days trades large wins net net_2025 net_2026 dd_pct missed partial unfinished halt outside ex3 reduced_halt passed",summary)
    save_csv(OUT/"signals.csv","arm decision asset ticket forecast_usdc prior_day",proposals)
    save_csv(OUT/"trades.csv","arm mode ticket "+TRADE.replace("forecast_bp","forecast_usdc"),orders)
    save_csv(OUT/"days.csv","arm mode scenario day prior_day net ex3",ledger)
    save_csv(OUT/"intervals.csv","arm scenario metric total net_2026 lo hi draws",stats)
    primary = SPEC["primary"]
    passed = all(row[-1] for row in summary if row[:2]==[primary,"guard"]) and all(
             r[5]>0 for r in stats if r[:2]==[primary,"normal"])
    files = ("simulation.csv","signals.csv","days.csv","trades.csv","intervals.csv","training.json")
    code = ("replay89.py","stop79.py","bench80.py","attribution44.py","plan40.json")
    atomic(OUT/"result.json",json.dumps(dict(spec=SPEC,passed=bool(passed),sources={f:digest(Path(f)) for f in code},
           files={f:digest(OUT/f) for f in files}),indent=2))


if __name__=="__main__":
    main()
