"""Replay the unchanged cross-quote minute signal and its timing-only control."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import json
import numpy as np
from minute61 import (ASSETS,QUOTES,DATES,DAY,END,LIMIT,OUT as PREVIOUS,PLAN,MinuteAccount,COST,signals,
                      SUMMARY,TRADE,stamp,utc,digest,verify,load,months,save_csv,read,atomic,
                      lower_priority,check,compare,proposals)
from intraday40 import tether,following
from attribution44 import intervals

OUT = Path("reports/earlier63")
RULES = json.loads(Path("plan63.json").read_text())
FIRST = stamp("2024-04-02")
CUT = stamp("2025-01-01")
DATES63 = np.arange(FIRST,stamp(END+"-01"),DAY,dtype=np.int64)
METHODS = ("relative","btc")
PERIODS = ("early","late","continuous")
BTC = ASSETS.index("BTC")


def previous_usdt(m):
    raw = np.stack([tether(a,m) for a in ASSETS],axis=1)
    check(np.isfinite(raw).all(),"Missing earlier data")
    px = np.divide(raw[:,:,5],raw[:,:,4],out=raw[:,:,0].copy(),where=raw[:,:,4]>0)
    return np.stack((px,raw[:,:,7],raw[:,:,5]-raw[:,:,7],raw[:,:,3]),axis=2).reshape(-1,1440,len(ASSETS),4)


def build():
    meta = verify()
    events,market,details = {},{},[]
    before = None
    with ProcessPoolExecutor(3,initializer=lower_priority) as pool:
        jobs = {m:pool.submit(previous_usdt,m) for m in months("2024-04","2024-12")}
        for m in months("2024-04",END):
            with load(meta,"USDC",m) as f:
                c = f["day"]
            if m in jobs:
                t = jobs.pop(m).result()
            else:
                with load(meta,"USDT",m) as f:
                    t = f["day"]
            check(c.shape==t.shape and len(c)*DAY==stamp(following(m)+"-01")-stamp(m+"-01"),"Clock mismatch")
            warm = int(before is None)
            if warm:
                before = [v[0,-1] for v in (c,t)]
            gap = signals(before,c[warm:],t[warm:])
            before = [v[-1,-1].copy() for v in (c,t)]
            for h,q in enumerate(QUOTES):
                for d,z in enumerate(gap):
                    now = stamp(m+"-01")+(d+warm)*DAY
                    signed = -z if h else z
                    rows = proposals(signed)
                    events[q,now] = rows
                    if rows:
                        market[q,now] = (c,t)[h][d+warm].copy()
                    for i,a,edge in rows:
                        details.append([q,utc(now+i*60000),ASSETS[a],edge+COST])
    for q in QUOTES:
        np.testing.assert_array_equal(sorted(d for quote,d in events if quote==q),DATES63)
    check(digest(PREVIOUS/"trades.csv")==RULES["reference"],"Changed reference")
    known = {(r["quote"],r["decision"],r["asset"]):float(r["gap_bp"]) for r in read("events.csv",PREVIOUS)}
    new = {(q,t,a):v for q,t,a,v in details if t[:4]!="2024"}
    check(set(known)==set(new),"Changed later signals")
    for k in known:
        compare(known[k],new[k])
    save_csv(OUT/"events.csv","quote decision asset gap_bp",details)
    return events,market


def calendar(period):
    if period=="early":
        return DATES63[DATES63<CUT]
    return DATES if period=="late" else DATES63


def run(account,period,method,events,market):
    for d in calendar(period):
        k = account.q,int(d)
        p = events[k]
        if method=="btc":
            p = [(i,BTC,edge) for i,a,edge in p]
        account.day(int(d),p,market.get(k))


def parity(accounts,summary):
    for r in read("simulation.csv",PREVIOUS):
        k = "late","relative",r["quote"],r["scenario"]
        row = summary[k]
        for key,value in zip(SUMMARY.split(),row,strict=True):
            if isinstance(value,str):
                check(r[key]==value,"Changed scenario "+key)
            else:
                compare(r[key],value)
        expected = [v for v in read("trades.csv",PREVIOUS) if v["quote"]==k[2] and v["scenario"]==k[3]]
        for old,new in zip(expected,accounts[k].trades,strict=True):
            for field,value in zip(TRADE.split(),new,strict=True):
                if isinstance(value,str):
                    check(old[field]==value,"Changed trade "+field)
                else:
                    compare(old[field],value)


def main():
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    events,market = build()
    result,trades,ledger,stats = [],[],[],[]
    accounts,summary = {},{}
    for period in PERIODS:
        for q in QUOTES:
            for method in METHODS:
                for s in PLAN["scenarios"]:
                    key = period,method,q,s
                    a = MinuteAccount(q,s)
                    run(a,period,method,events,market)
                    reduced = MinuteAccount(q,s,sorted(a.days,key=a.days.get,reverse=True)[:3])
                    run(reduced,period,method,events,market)
                    accounts[key],summary[key] = a,a.summary(reduced)
                    row = [period,method,*summary[key]]
                    if period=="early":
                        row[7],row[9],row[-1] = None,None,None
                    result.append(row)
                    if s=="normal":
                        print(row,flush=True)
                    trades.extend([[period,method,*r] for r in a.trades])
                    ledger.extend([[*key,utc(d)[:10],v,reduced.days[d]] for d,v in a.days.items()])
            dates = calendar(period)
            rel,btc = [np.array([accounts[period,m,q,"normal"].days[d] for d in dates]) for m in METHODS]
            _,ci,n = intervals(np.column_stack((np.ones(len(rel)),rel,btc,rel-btc)))
            for j,(label,net) in enumerate(zip((*METHODS,"difference"),(rel,btc,rel-btc))):
                stats.append([period,q,label,net.sum(),*(ci[:,j]*len(net)),n])
    parity(accounts,summary)
    save_csv(OUT/"simulation.csv","period method "+SUMMARY,result)
    save_csv(OUT/"trades.csv","period method "+TRADE.replace("forecast_bp","excess_gap_bp"),trades)
    save_csv(OUT/"days.csv","period method quote scenario day net replay_ex3",ledger)
    save_csv(OUT/"intervals.csv","period quote method net lo hi draws",stats)
    passed = {m:all(bool(row[-1]) for row in result if row[:2]==["continuous",m]) for m in METHODS}
    atomic(OUT/"result.json",json.dumps(dict(spec=RULES,passed=passed,later_parity=True,
        code=digest(Path(__file__)),engine=digest(Path("minute61.py")),signal=digest(Path("relative60.py")),
        events=digest(OUT/"events.csv"),trades=digest(OUT/"trades.csv")),indent=2))


if __name__=="__main__":
    main()
