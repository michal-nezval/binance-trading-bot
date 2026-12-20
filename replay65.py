"""Reprice each buy and liquidation using the correct aggressor side of public prints."""
from pathlib import Path
from collections import defaultdict
import json
import numpy as np
from prints65 import (CACHE,OUT,PRIOR,ASSETS,circle,selection,read,save_csv,atomic,lower_priority,
                      check,digest,stamp)
from earlier63 import DATES63,PLAN,MinuteAccount,compare,utc,SUMMARY,TRADE,COST
from minute61 import execute,TICKET,rates
from attribution44 import intervals


def prices(amt,close,blended=False):
    bq,bv,sq,sv,_ = amt.T
    px = np.divide(bv+sv,bq+sq,out=close.copy(),where=bq+sq>0)
    bid = px if blended else np.divide(bv,bq,out=px.copy(),where=bq>0)
    ask = px if blended else np.divide(sv,sq,out=px.copy(),where=sq>0)
    return bid,np.column_stack((ask,bv,sv,close))


def inputs():
    manifest = json.loads((OUT/"manifest.json").read_text())
    check(manifest["archives"]==digest(OUT/"archives.csv") and
          manifest["events"]==digest(PRIOR/"events.csv") and
          manifest["source"]==digest(Path("prints65.py")),"Stale print evidence")
    panel = {}
    for r in read("archives.csv",OUT):
        day,a = r["day"],r["asset"]
        path = CACHE/f"{a}USDC-trades-{day}.npz"
        check(digest(path)==r["local_sha"],"Changed print data")
        with np.load(path,allow_pickle=False) as data:
            amt = data["amounts"]
        j = (int(day[8:])-1)*1440
        close = circle(a,day[:7])[j:j+1440,3]
        panel[day,a] = (prices(amt,close,True),prices(amt,close))
    check(sorted(panel)==selection(),"Incomplete data")
    events = defaultdict(list)
    for r in read("events.csv",PRIOR):
        if r["quote"]=="USDC" and r["relative"]=="1":
            t = r["decision"]
            minute = int(t[11:13])*60+int(t[14:])
            events[stamp(t[:10])].append((minute,r["asset"],float(r["gap_bp"])-COST,panel[t[:10],r["asset"]]))
    return events


def fill(priceset,i,budget,s):
    # This array describes a single order path. Only its entry uses the buy price.
    buys,sales = priceset
    market = sales.copy()
    first = i+rates(s)[0]
    market[first,0] = buys[first]
    return execute(market[:,None,:],0,i,budget,s)


def replay(events,side,scenario,excluded=()):
    a = MinuteAccount("USDC",scenario,excluded)
    for stamp_day in DATES63:
        d = int(stamp_day)
        a.days[d] = 0.
        if a.halt or d in a.excluded:
            continue
        until = -1
        before = a.cash
        for i,asset,signal,panel in events.get(d,()):
            if i<=until:
                continue
            budget = min(a.cash*PLAN["limit"],TICKET)
            trade = fill(panel[side],i,budget,scenario)
            if trade is None:
                a.missed += 1
                continue
            start,last,reason,paid,qty,left,value,net,path = trade
            check(i<start<last<1440 and paid<=budget and 0<=left<=qty and signal>0,"Invalid fill")
            until = last
            a.partial += int(paid<budget-1e-8)
            a.unfinished += int(left>0)
            a.trades.append([a.q,scenario,utc(d+i*60000),utc(d+start*60000),utc(d+last*60000),asset,
                             signal,reason,budget,paid,qty,left,value,net])
            for change in path:
                equity = a.cash+change
                a.peak = max(equity,a.peak)
                a.dd = max(a.dd,1.-equity/a.peak)
            a.cash += net
            if left>0 or a.dd>=.02:
                a.halt = ("inventory" if left else "drawdown")+" "+utc(d+last*60000)
                break
        a.days[d] = a.cash-before
    return a


def parity(a,row):
    def original(name):
        return [r for r in read(name+".csv",PRIOR) if r["period"]=="continuous" and
                r["method"]=="relative" and r["quote"]==a.q and r["scenario"]==a.scenario]
    fields = TRADE.replace("forecast_bp","excess_gap_bp")
    for old,new in zip(original("trades"),a.trades,strict=True):
        for k,v in zip(fields.split(),new,strict=True):
            if isinstance(v,str):
                check(v==old[k],"Changed trade "+k)
            else:
                compare(v,old[k])
    ref, = original("simulation")
    for k,v in zip(SUMMARY.split(),row,strict=True):
        if isinstance(v,str):
            check(v==ref[k],"Changed summary "+k)
        else:
            compare(v,ref[k])


def main():
    lower_priority()
    events = inputs()
    results,trades,ledger,stats = [],[],[],[]
    for s in PLAN["scenarios"]:
        daily = []
        for side,method in enumerate(("blended","directional")):
            a = replay(events,side,s)
            reduced = replay(events,side,s,sorted(a.days,key=a.days.get,reverse=True)[:3])
            row = a.summary(reduced)
            if not side:
                parity(a,row)
            results.append([method,*row])
            trades.extend([[method,*r] for r in a.trades])
            ledger.extend([[method,s,utc(d)[:10],v,reduced.days[d]] for d,v in a.days.items()])
            daily.append(np.array(list(a.days.values())))
            print(method,*row,flush=True)
        daily.append(daily[1]-daily[0])
        _,ci,n = intervals(np.column_stack((np.ones(len(DATES63)),*daily)))
        for j,label in enumerate(("blended","directional","difference")):
            stats.append([s,label,daily[j].sum(),*(ci[:,j]*len(DATES63)),n])
    save_csv(OUT/"simulation.csv","method "+SUMMARY,results)
    save_csv(OUT/"trades.csv","method "+TRADE.replace("forecast_bp","excess_gap_bp"),trades)
    save_csv(OUT/"days.csv","method scenario day net replay_ex3",ledger)
    save_csv(OUT/"intervals.csv","scenario method net lo hi draws",stats)
    atomic(OUT/"result.json",json.dumps(dict(verified_blended=True,source=digest(Path(__file__)),
        manifest=digest(OUT/"manifest.json"),ledger=digest(OUT/"trades.csv")),indent=2))


if __name__=="__main__":
    main()
