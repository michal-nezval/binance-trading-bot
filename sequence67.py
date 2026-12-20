"""Chronological participation at each recorded taker print, with original minute risk marks."""
from pathlib import Path
from zipfile import ZipFile
from collections import defaultdict
import json
import numpy as np
from source67 import OUT,SPEC,target,inventory
from prints65 import CACHE,side_value
from replay65 import (inputs,replay as original,OUT as PRIOR,MinuteAccount,DATES63,PLAN,rates,TICKET,
                      SUMMARY,TRADE,stamp,utc,digest,atomic,lower_priority,read,save_csv,check,compare,intervals)
from minute61 import sell_time

MIN = 60_000_000  # microseconds


def tape(r):
    p = target(r)
    check(digest(p)==r["official_sha"],"Unverified prints")
    day = r["day"]
    start = stamp(day)*1000
    scale = 1000 if day<"2025-01-01" else 1
    records = np.empty((int(r["trades"]),4),dtype=np.float64)
    k = 0
    with ZipFile(p) as arc,arc.open(p.stem+".csv") as stream:
        while True:
            batch = stream.readlines(12_000_000)
            if not batch:
                break
            x = np.loadtxt(batch,delimiter=",",usecols=(4,2,3,5),converters={5:side_value},ndmin=2)
            records[k:k+len(x)] = x
            k += len(x)
    check(k==len(records),"Wrong trade count")
    records[:,0] = records[:,0]*scale-start
    time,size,quote,side = records.T
    check(time[0]>=0 and time[-1]<1440*MIN and (np.diff(time)>=0).all(),"Invalid tape timestamps")
    calc = np.column_stack([np.bincount(time.astype(np.int64)//MIN,weights=w,minlength=1440)
                            for w in (size*(1-side),quote*(1-side),size*side,quote*side,None)])
    cached = CACHE/(p.stem+".npz")
    check(digest(cached)==r["local_sha"],"Minute control changed")
    with np.load(cached,allow_pickle=False) as data:
        np.testing.assert_allclose(calc,data["amounts"],rtol=1e-10,atol=1e-7)
    return tuple(tuple(np.ascontiguousarray(col) for col in records[side==s,:3].T) for s in (0,1))


def consume(stream,start,stop,cap,share,buy):
    times,qty,quote = stream
    lo,hi = np.searchsorted(times,[start*MIN,stop*MIN])
    if hi==lo:
        return None
    unit,other = (quote,qty) if buy else (qty,quote)
    # End the order at the first print reaching the cap, taking just the remainder.
    # Short chunks avoid scanning a whole day for a sell that fills in seconds.
    filled,value = 0.,0.
    for pos in range(lo,hi,256):
        bound = min(hi,pos+256)
        cumulative = filled+share*np.cumsum(unit[pos:bound])
        j = int(np.searchsorted(cumulative,cap))
        value += share*other[pos:pos+j].sum()
        if j<len(cumulative):
            previous = filled if j==0 else cumulative[j-1]
            ix = pos+j
            value += (cap-previous)*other[ix]/unit[ix]
            return cap,value,int(times[lo]),int(times[ix])
        filled = cumulative[-1]
    return filled,value,int(times[lo]),int(times[hi-1])


def execute(tapes,close,i,budget,scenario):
    delay,share,buy,sell = rates(scenario)
    first = i+delay
    entry = consume(tapes[0],first,first+1,budget/buy,share,True)
    if entry is None:
        return None
    spent,qty,begin,done = entry
    check(spent>0 and qty>0,"Empty entry")
    paid = min(budget,spent*buy)
    when,reason = sell_time(close,i,spent/qty)
    sale = when+delay
    path = list(qty*close[first:sale]*sell-paid)
    left,received = qty,0.
    first_sale,last_sale = None,None
    for j in range(sale,1440):
        leg = consume(tapes[1],j,j+1,left,share,False)
        if leg is not None:
            amount,proceeds,time,last_sale = leg
            if first_sale is None:
                first_sale = time
            left -= amount
            received += proceeds
        path.append((received+left*close[j])*sell-paid)
        if left<=qty*1e-12:
            left = 0.
            break
    path[-1] = received*sell-paid
    delays = [(v-first*MIN)/1e6 for v in (begin,done)]
    delays.extend(None if v is None else (v-sale*MIN)/1e6 for v in (first_sale,last_sale))
    return first,j,reason,paid,qty,left,received,path[-1],path,delays


def daily(events,streams,scenario,excluded=()):
    a = MinuteAccount("USDC",scenario,excluded)
    a.latencies = []
    for day in DATES63:
        d = int(day)
        before = a.cash
        a.days[d] = 0.
        if a.halt or d in a.excluded:
            continue
        previous = -1
        for i,asset,signal,panel in events.get(d,()):
            if i<=previous:
                continue
            budget = min(a.cash*PLAN["limit"],TICKET)
            result = execute(streams[d,asset],panel[1][1][:,3],i,budget,scenario)
            if result is None:
                a.missed += 1
                continue
            start,last,reason,paid,qty,left,value,net,path,delays = result
            check(previous<i<start<last<1440 and paid<=budget and 0<=left<=qty,"Invalid trade")
            a.partial += int(paid<budget-1e-8)
            a.unfinished += int(left>0)
            a.trades.append([a.q,scenario,utc(d+i*60000),utc(d+start*60000),utc(d+last*60000),asset,
                            signal,reason,budget,paid,qty,left,value,net])
            a.latencies.append(delays)
            for change in path:
                equity = a.cash+change
                a.peak = max(equity,a.peak)
                a.dd = max(a.dd,1.-equity/a.peak)
            previous = last
            a.cash += net
            if left>0 or a.dd>=.02:
                a.halt = ("inventory" if left else "drawdown")+" "+utc(d+last*60000)
                break
        a.days[d] = a.cash-before
    return a


def main():
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    check(digest(PRIOR/"trades.csv")==SPEC["reference"],"Changed model 65")
    events = inputs()
    streams = {}
    for n,r in enumerate(inventory(),1):
        streams[stamp(r["day"]),r["asset"]] = tape(r)
        if n%10==0:
            print("Verified",n,flush=True)
    rows,trades,fixed,ledger,stats = [],[],[],[],[]
    for s in PLAN["scenarios"]:
        old = original(events,1,s)
        expected = [r for r in read("trades.csv",PRIOR) if r["method"]=="directional" and r["scenario"]==s]
        for r,trade in zip(expected,old.trades,strict=True):
            for field,value in zip(TRADE.replace("forecast_bp","excess_gap_bp").split(),trade,strict=True):
                if isinstance(value,str):
                    check(r[field]==value,"Changed minute ledger")
                else:
                    compare(r[field],value)
            d,asset = stamp(r["decision"][:10]),r["asset"]
            minute = int(r["decision"][11:13])*60+int(r["decision"][14:])
            panel, = [v[3][1] for v in events[d] if v[0]==minute and v[1]==asset]
            result = execute(streams[d,asset],panel[1][:,3],minute,float(r["budget"]),s)
            check(result is not None,"Lost matched entry")
            compare(result[3],trade[9])
            fixed.append([s,r["decision"],asset,r["reason"],result[2],trade[-1],result[7],result[7]-trade[-1],
                          *result[-1]])
        a = daily(events,streams,s)
        reduced = daily(events,streams,s,sorted(a.days,key=a.days.get,reverse=True)[:3])
        rows.append(a.summary(reduced))
        trades.extend([r+times for r,times in zip(a.trades,a.latencies,strict=True)])
        ledger.extend([[s,utc(d)[:10],old.days[d],v,reduced.days[d]] for d,v in a.days.items()])
        net = np.array(list(a.days.values()))
        delta = net-np.array(list(old.days.values()))
        _,ci,n = intervals(np.column_stack((np.ones(len(net)),net,delta)))
        for j,(label,v) in enumerate((("net",net),("delta",delta))):
            stats.append([s,label,v.sum(),*(ci[:,j]*len(v)),n])
        print(rows[-1],flush=True)
    timing = " buy_first_s buy_last_s sell_first_s sell_last_s"
    save_csv(OUT/"simulation.csv",SUMMARY,rows)
    save_csv(OUT/"trades.csv",TRADE.replace("forecast_bp","excess_gap_bp")+timing,trades)
    save_csv(OUT/"fixed.csv","scenario decision asset reason65 reason67 net65 net67 delta"+timing,fixed)
    save_csv(OUT/"days.csv","scenario day net65 net67 replay_ex3",ledger)
    save_csv(OUT/"intervals.csv","scenario metric total lo hi draws",stats)
    atomic(OUT/"result.json",json.dumps(dict(spec=SPEC,archives=len(streams),reproduced65=True,
        passed=all(bool(r[-1]) for r in rows),code=digest(Path(__file__)),trades=digest(OUT/"trades.csv")),indent=2))


if __name__=="__main__":
    main()
