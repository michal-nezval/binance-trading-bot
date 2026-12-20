"""Veto discount signals when recent quiet half-hours could not absorb a full exit."""
from pathlib import Path
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import json
import numpy as np
from earlier63 import (OUT as PRIOR,ASSETS,BTC,QUOTES,DAY,END,PLAN,METHODS,PERIODS,MinuteAccount,DATES63,
                       SUMMARY,TRADE,stamp,utc,digest,verify,load,months,save_csv,read,atomic,
                       lower_priority,check,compare,previous_usdt,calendar,run,COST,CUT)
from audit63 import audit

OUT = Path("reports/capacity64")
RULES = json.loads(Path("plan64.json").read_text())
SHARE = PLAN["scenarios"]["thin"][1]
TICKET = PLAN["max_ticket"]


def capacity(prefix):
    if prefix.shape!=(1440,) or not np.isfinite(prefix).all() or np.any(prefix<0):
        raise ValueError("Invalid completed turnover history")
    total = np.r_[0.,prefix.cumsum()]
    return SHARE*max(0.,float(np.min(total[30:]-total[:-30])))


def build():
    check(digest(PRIOR/"events.csv")==json.loads((PRIOR/"result.json").read_text())["events"],"Stale proposals")
    source = read("events.csv",PRIOR)
    by_day = defaultdict(list)
    for r in source:
        by_day[r["quote"],stamp(r["decision"][:10])].append(r)
    proposals = {m:{} for m in METHODS}
    meta = verify()
    market,rows = {},[]
    prev = {}
    with ProcessPoolExecutor(3,initializer=lower_priority) as pool:
        jobs = {m:pool.submit(previous_usdt,m) for m in months("2024-04","2024-12")}
        for m in months("2024-04",END):
            for q in QUOTES:
                if q=="USDT" and m in jobs:
                    panel = jobs.pop(m).result()
                else:
                    with load(meta,q,m) as f:
                        panel = f["day"]
                for d,day in enumerate(panel):
                    now = stamp(m+"-01")+d*DAY
                    if now>=DATES63[0]:
                        k = q,now
                        for method in METHODS:
                            proposals[method][k] = []
                        if by_day[k]:
                            sales = np.concatenate((prev[q][:,:,2],day[:,:,2]))
                            for r in by_day[k]:
                                a = ASSETS.index(r["asset"])
                                when = r["decision"]
                                i = int(when[11:13])*60+int(when[14:])
                                original = float(r["gap_bp"])-COST
                                signal,btc = [capacity(sales[i:i+1440,j]) for j in (a,BTC)]
                                rows.append([q,when,r["asset"],float(r["gap_bp"]),signal,btc,
                                             int(signal>=TICKET),int(min(signal,btc)>=TICKET)])
                                if signal>=TICKET:
                                    market.setdefault(k,day.copy())
                                    proposals["relative"][k].append((i,a,original))
                                    if btc>=TICKET:
                                        proposals["btc"][k].append((i,a,original))
                    prev[q] = day.copy()
    check(len(rows)==len(source),"Missing proposals")
    save_csv(OUT/"events.csv","quote decision asset gap_bp signal_capacity btc_capacity relative btc",rows)
    groups = []
    for q in QUOTES:
        for year in ("2024","2025","2026"):
            group = [r for r in rows if r[0]==q and r[1].startswith(year)]
            groups.append([q,year,len(group),sum(r[-2] for r in group),sum(r[-1] for r in group)])
    save_csv(OUT/"coverage.csv","quote year proposals relative btc",groups)
    print(groups,flush=True)
    return proposals,market


def main():
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    events,market = build()
    summary,ledger,trades = [],[],[]
    for period in PERIODS:
        for q in QUOTES:
            for method in METHODS:
                for s in PLAN["scenarios"]:
                    a = MinuteAccount(q,s)
                    run(a,period,method,events[method],market)
                    reduced = MinuteAccount(q,s,sorted(a.days,key=a.days.get,reverse=True)[:3])
                    run(reduced,period,method,events[method],market)
                    row = [period,method,*a.summary(reduced)]
                    if period=="early":
                        row[7],row[9],row[-1] = None,None,None
                    if q=="USDC" and s=="normal":
                        print(row,flush=True)
                    summary.append(row)
                    ledger.extend([[period,method,q,s,utc(d)[:10],v,reduced.days[d]] for d,v in a.days.items()])
                    trades.extend([[period,method,*r] for r in a.trades])
    save_csv(OUT/"simulation.csv","period method "+SUMMARY,summary)
    save_csv(OUT/"trades.csv","period method "+TRADE.replace("forecast_bp","excess_gap_bp"),trades)
    save_csv(OUT/"days.csv","period method quote scenario day net replay_ex3",ledger)
    passed = {m:all(bool(r[-1]) for r in summary if r[:2]==["continuous",m]) for m in METHODS}
    atomic(OUT/"result.json",json.dumps(dict(spec=RULES,passed=passed,code=digest(Path(__file__)),
        engine=digest(Path("minute61.py")),events=digest(OUT/"events.csv"),trades=digest(OUT/"trades.csv")),indent=2))
    audit(OUT)


if __name__=="__main__":
    main()
