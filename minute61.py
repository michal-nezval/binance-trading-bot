"""Sparse minute-by-minute relative price signals with an independent quarter-hour parity run."""
from pathlib import Path
import json
import numpy as np
from relative60 import (OUT as QUARTER,ASSETS,DAY,END,LAST,PLAN,atomic,digest,lower_priority,
                        months,stamp,utc,save_csv,verify,load,discounts,scores,COST,DELAY,DATES)
from intraday40 import rates,TICKET
from replay40 import Account
from trail48 import SUMMARY,TRADE
from verify40 import read,compare,check

OUT = Path("reports/minute61")
RULES = json.loads(Path("plan61.json").read_text())
LIMIT = 15*(LAST-1)+1
CLOSE = LAST*15
QUOTES = ("USDC","USDT")


def signals(prev,c,t):
    observed = [np.concatenate((np.concatenate((p[None],v[:-1,-1]))[:,None],v[:,:LIMIT-1]),axis=1)
                for p,v in zip(prev,(c,t))]
    return discounts(*observed)


def sell_time(close,start,price):
    for k in range(start+15,CLOSE+1,15):
        j = k-1
        if close[j]<=price*(1-PLAN["stop"]):
            return k,"risk"
        if k>=start+45 and close[j]<close[j-15]<close[j-30]:
            return k,"decline"
    return CLOSE,"risk" if close[CLOSE-1]<=price*(1-PLAN["stop"]) else "close"


def execute(day,a,start,budget,scenario):
    if not (0<=start<LIMIT and 0<=a<len(ASSETS) and 0<budget<=TICKET):
        raise ValueError("Invalid minute order")
    delay,share,buy,sell = rates(scenario)
    first = start+delay
    px,vol = day[first,a,:2]
    paid = min(budget,vol*share*buy)
    if paid<=0 or budget<PLAN["minimum_submitted"]:
        return None
    qty = paid/(px*buy)
    when,reason = sell_time(day[:,a,3],start,px)
    sale = when+delay
    left,value = qty,0.
    path = list(qty*day[first:sale,a,3]*sell-paid)
    for j in range(sale,len(day)):
        vwap,_,turnover,close = day[j,a]
        take = min(left,share*turnover/vwap)
        value += take*vwap
        left -= take
        path.append((value+left*close)*sell-paid)
        if left<=qty*1e-12:
            left = 0.
            break
    path[-1] = value*sell-paid
    return first,j,reason,paid,qty,left,value,path[-1],path


class MinuteAccount(Account):
    def day(self,now,proposals,market):
        check(now not in self.days and now%DAY==0,"Invalid day")
        self.days[now] = 0.
        if now in self.excluded or self.halt:
            return
        previous = -1
        before = self.cash
        for i,a,edge in proposals:
            if previous>=i:
                continue
            budget = min(TICKET,self.cash*PLAN["limit"])
            trade = execute(market,a,i,budget,self.scenario)
            if trade is None:
                self.missed += 1
                continue
            first,last,reason,paid,qty,left,value,net,marks = trade
            check(previous<i<first<last<1440 and edge>0 and 0<=left<=qty,"Invalid trade")
            previous = last
            self.partial += int(paid<budget-1e-8)
            self.unfinished += int(left>0)
            self.trades.append([self.q,self.scenario,utc(now+i*60000),utc(now+first*60000),utc(now+last*60000),
                                ASSETS[a],edge,reason,budget,paid,qty,left,value,net])
            equity = self.cash+np.asarray(marks)
            peak = np.maximum.accumulate(np.r_[self.peak,equity])[1:]
            self.dd = max(self.dd,float((1-equity/peak).max()))
            self.peak = float(peak[-1])
            self.cash += net
            if left>0 or self.dd>=.02:
                self.halt = ("inventory" if left else "drawdown")+" "+utc(now+last*60000)
                break
        self.days[now] = self.cash-before


def proposals(gap):
    p = scores(gap)
    return [(int(i),int(p[i].argmax()),float(p[i].max())) for i in np.flatnonzero(p.max(1)>0)]


def parity(accounts,reduced):
    for row in read("simulation.csv",QUARTER):
        k = row["quote"],row["scenario"],15
        actual = accounts[k].summary(reduced[k])
        for key,v in zip(SUMMARY.split(),actual):
            if isinstance(v,str):
                check(row[key]==v,"Changed field "+key)
            else:
                compare(row[key],v)
    for r,a in zip(read("trades.csv",QUARTER),(r for k,v in accounts.items() if k[-1]==15 for r in v.trades),strict=True):
        for key,val in zip(TRADE.split(),a):
            if isinstance(val,str):
                check(r[key]==val,"Quarter-hour ledger mismatch")
            else:
                compare(r[key],val)


def main():
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    meta = verify()
    info = json.loads((QUARTER/"training.json").read_text())
    check(digest(QUARTER/"scores.npz")==info["scores"],"Changed quarter-hour scores")
    with np.load(QUARTER/"scores.npz",allow_pickle=False) as data:
        control = {q:data[q] for q in QUOTES}
        np.testing.assert_array_equal(data["t"],DATES)
    keys = [(q,s,n) for q in QUOTES for s in PLAN["scenarios"] for n in (15,1)]
    accounts = {k:MinuteAccount(*k[:2]) for k in keys}
    pending,events,stats = {},[],[]
    prev,idx = None,0
    for m in months("2024-12",END):
        panels = []
        for q in QUOTES:
            with load(meta,q,m) as f:
                panels.append(f["day"])
        if prev is not None:
            gap = signals(prev,*panels)
            for h,q in enumerate(QUOTES):
                signed = gap if not h else -gap
                np.testing.assert_allclose(scores(signed[:,::15]),control[q][idx:idx+len(signed)],atol=1e-10,rtol=0.)
                for d,z in enumerate(signed):
                    now = stamp(m+"-01")+d*DAY
                    check(now==DATES[idx+d],"Clock drift")
                    rows = proposals(z)
                    pending[q,now,1] = rows
                    pending[q,now,15] = [r for r in rows if r[0]%15==0]
                    for n in (15,1):
                        stats.append([q,n,utc(now)[:10],int(np.isfinite(z[::n]).sum()),float(np.nanmax(z[::n]))])
                    for i,a,edge in rows:
                        later = [v[d,i+DELAY] for v in panels]
                        after = discounts(later[0][None],later[1][None],field=0)[0,a]*(1 if h==0 else -1)
                        events.append([q,utc(now+i*60000),ASSETS[a],int(i%15==0),edge+COST,after,
                                       int(later[h][a,1]>0)])
            idx += len(gap)
        prev = [v[-1,-1].copy() for v in panels]
    check(idx==len(DATES),"Incomplete calendar")
    def run(target):
        for q in QUOTES:
            for m in months("2025-01",END):
                with load(meta,q,m) as f:
                    panel = f["day"]
                for d,day in enumerate(panel):
                    now = stamp(m+"-01")+d*DAY
                    for s in PLAN["scenarios"]:
                        for n in (15,1):
                            target[q,s,n].day(now,pending[q,now,n],day)
    run(accounts)
    reduced = {k:MinuteAccount(*k[:2],sorted(a.days,key=a.days.get,reverse=True)[:3]) for k,a in accounts.items()}
    run(reduced)
    parity(accounts,reduced)
    rows = [accounts[k].summary(reduced[k]) for k in keys if k[-1]==1]
    save_csv(OUT/"simulation.csv",SUMMARY,rows)
    save_csv(OUT/"trades.csv",TRADE,(r for k in keys if k[-1]==1 for r in accounts[k].trades))
    save_csv(OUT/"days.csv","quote scenario day net replay_ex3",
        ([*k[:2],utc(d)[:10],v,reduced[k].days[d]] for k in keys if k[-1]==1 for d,v in accounts[k].days.items()))
    save_csv(OUT/"coverage.csv","quote cadence day eligible highest_bp",stats)
    save_csv(OUT/"events.csv","quote decision asset quarter gap_bp delayed_bp buy_available",events)
    details = []
    for q in QUOTES:
        for n in (15,1):
            for year in ("","2025","2026"):
                r = [row for row in events if row[0]==q and (n==1 or row[3]) and row[1].startswith(year)]
                sample = [v for v in r if v[-1] and np.isfinite(v[5])]
                details.append([q,n,year or "all",sum(v[3] for v in stats if v[0]==q and v[1]==n and v[2].startswith(year)),
                    len(r),len({v[1][:10] for v in r}),len(sample),sum(v[5]>COST for v in sample),
                    *[float(np.median([v[j] for v in sample])) if sample else None for j in (4,5)]])
    save_csv(OUT/"decay.csv","quote cadence period eligible proposals days matched above_cost decision_median delayed_median",details)
    atomic(OUT/"result.json",json.dumps(dict(spec=RULES,quarter_parity=True,passed=all(r[-1] for r in rows),
        code=digest(Path(__file__)),signal=digest(Path("relative60.py")),trades=digest(OUT/"trades.csv")),indent=2))
    print(rows,details[:6])


if __name__=="__main__":
    main()
