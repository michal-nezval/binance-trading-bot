"""Portfolio replay with a single position and mandatory intraday liquidation."""
import json
import math
from pathlib import Path
import numpy as np

from intraday40 import (PLAN, ASSETS, LAST, TICKET, DAY, END, OUT, CACHE, VERSION, months,
                        utc, stamp, digest, execute, rates, lower_priority, atomic)
from walk40 import LEFT, RIGHT, load, verify, save_csv

MIN = 60000


class Account:
    def __init__(self,q,scenario,excluded=()):
        self.q,self.scenario = q,scenario
        self.excluded = set(excluded)
        self.cash = self.peak = float(PLAN["initial_cash"])
        self.dd = 0.
        self.days = {}
        self.trades = []
        self.missed = self.partial = self.unfinished = 0
        self.halt = ""

    def day(self,now,p,market,*,order=execute):
        if now%DAY or now in self.days or p.shape!=(LAST,len(ASSETS)) or not np.isfinite(p).all():
            raise ValueError("Invalid daily signals")
        self.days[now] = 0.
        if now in self.excluded or self.halt:
            return
        before = self.cash
        previous = -1
        for i in np.flatnonzero(p.max(1)>0):
            # At minute i*15 we only know fills through i*15-1.
            if previous>=i*15:
                continue
            a = int(np.argmax(p[i]))
            budget = min(TICKET,self.cash*PLAN["limit"])
            trade = order(market,a,int(i),budget,self.scenario,mark=True)
            if trade is None:
                self.missed += 1
                continue
            start,last,reason,paid,qty,left,value,net,marks = trade
            if not (previous<start<last<1440 and paid<=budget+1e-8 and 0<=left<=qty):
                raise ValueError("Inventory constraint")
            previous = last
            self.partial += int(paid<budget-1e-8)
            self.unfinished += int(left>0)
            self.trades.append([self.q,self.scenario,utc(now+int(i)*15*MIN),utc(now+start*MIN),
                utc(now+last*MIN),ASSETS[a],float(p[i,a]),reason,budget,paid,qty,left,value,net])
            equity = self.cash+np.asarray(marks)
            peak = np.maximum.accumulate(np.r_[self.peak,equity])[1:]
            self.dd = max(self.dd,float((1-equity/peak).max()))
            self.peak = float(peak[-1])
            self.cash += net
            if left>0 or self.dd>=.02:
                self.halt = ("inventory" if left else "drawdown")+" "+utc(now+last*MIN)
                break
        self.days[now] = self.cash-before

    def summary(self,reduced):
        net = self.cash-PLAN["initial_cash"]
        if not math.isclose(math.fsum(r[-1] for r in self.trades),net,abs_tol=1e-7):
            raise ValueError("Unbalanced ledger")
        days = len({r[2][:10] for r in self.trades})
        recent = math.fsum(v for d,v in self.days.items() if d>=stamp("2026-01-01"))
        ex3 = reduced.cash-PLAN["initial_cash"]
        passed = bool(not self.halt and not reduced.halt and days>=30 and min(net,recent,ex3)>0)
        return [self.q,self.scenario,days,len(self.trades),sum(r[-1]>0 for r in self.trades),
                sum(r[2][:4]=="2026" for r in self.trades),net,recent,ex3,self.dd*100,self.missed,
                self.partial,self.unfinished,self.halt,reduced.halt,
                " ".join(utc(d)[:10] for d in sorted(reduced.excluded)),int(passed)]


def run(meta,q,scores,excluded=None):
    accounts = {s:Account(q,s,() if excluded is None else excluded[s]) for s in PLAN["scenarios"]}
    idx = 0
    for month in months(PLAN["start"][:7],END):
        with load(meta,q,month) as block:
            market = block["day"]
        for i,day in enumerate(market):
            now = stamp(month+"-01")+i*DAY
            if now!=LEFT+idx*DAY:
                raise ValueError("Date mismatch")
            for account in accounts.values():
                account.day(now,scores[idx],day)
            idx+=1
    if idx!=len(scores) or LEFT+idx*DAY!=RIGHT:
        raise ValueError("Incomplete simulation")
    return accounts


def main():
    replay(OUT,digest(Path("walk40.py")))


def replay(out,trainer,*,benchmark=None):
    lower_priority()
    meta = verify()
    training = json.loads((out/"training.json").read_text())
    if (training["sources"]!=VERSION or training["scores"]!=digest(out/"scores.npz")
        or training["manifest"]!=digest(CACHE/"manifest.json") or training["trainer"]!=trainer):
        raise ValueError("Training evidence changed")
    rows,trades,days = [],[],[]
    with np.load(out/"scores.npz",allow_pickle=False) as scores:
        np.testing.assert_array_equal(scores["t"],np.arange(LEFT,RIGHT,DAY,dtype=np.int64))
        for q in ("USDC","USDT"):
            accounts = run(meta,q,scores[q])
            top = {s:sorted(a.days,key=a.days.get,reverse=True)[:3] for s,a in accounts.items()}
            reduced = run(meta,q,scores[q],top)
            for s,a in accounts.items():
                r = a.summary(reduced[s])
                rows.append(r)
                print(*r,flush=True)
                trades.extend(a.trades)
                days.extend([[q,s,utc(d)[:10],v,reduced[s].days[d]] for d,v in a.days.items()])
    save_csv(out/"simulation.csv","quote scenario days trades wins trades_2026 net net_2026 ex3 dd_pct missed partial unfinished halt reduced_halt excluded passed",rows)
    save_csv(out/"trades.csv","quote scenario decision entry last_attempt asset forecast_bp reason budget cost qty residual proceeds_before_costs net",trades)
    save_csv(out/"days.csv","quote scenario day net replay_ex3",days)
    better = True
    if benchmark is not None:
        primary, = [r for r in rows if r[:2]==["USDC","normal"]]
        better = primary[6]>float(benchmark["net"]) and primary[7]>float(benchmark["net_2026"])
    atomic(out/"result.json",json.dumps(dict(passed=bool(len(rows)==6 and all(r[-1] for r in rows) and better),
        plan=PLAN,training=training,replay=digest(Path(__file__)),benchmark=benchmark),indent=2))


if __name__=="__main__":
    main()
