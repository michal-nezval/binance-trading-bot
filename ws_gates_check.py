"""Verify historical L2 fills independently and compare whole-day portfolios."""
from concurrent.futures import ProcessPoolExecutor
import math

from report import save_csv
from ws_gates import DAYS,FRESH,MARKETS,MINUTES,DEST,RULES,GATES,FIELDS
from ws_replay_audit import read,verify,original,check,CAPITAL


def audit_day(day):
    trades=[r for r in read("gates/trades.csv") if r["day"]==day]
    days=read("gates/days.csv")
    books={}
    for asset in MARKETS:
        times={int(v) for r in trades if r["asset"]==asset for k,v in r.items() if k.endswith("_ms")}
        if times:
            books[asset]=original(day,asset+"USDT",MINUTES,times)
    results=[]
    for name in RULES:
        record,=[r for r in days if (r["day"],r["omitted"])==(day,name)]
        n=wins=interrupted=0
        gross=net=0.
        last=None
        for r in trades:
            if r["omitted"]!=name:
                continue
            if last and int(r["signal_ms"])<last+1800000:
                raise ValueError("Cooldown violated")
            last=int(r["exit_ms"])
            g,pnl=verify(dict(r,gross_usdt=r["gross"],net_usdt=r["net"]),books[r["asset"]],CAPITAL+net)
            n+=1
            wins+=pnl>0
            gross+=g
            net+=pnl
            interrupted+=int(r["exposure_gaps"])>0
        for k,v in (("trades",n),("wins",wins),("gross",gross),("net",net)):
            check(float(record[k]),v)
        if not n<=int(record["signals"]) or n>3:
            raise ValueError("Inconsistent daily count")
        results.append([day,name,n,wins,gross,gross-net,net,interrupted])
    if sum(r[2] for r in results)!=len(trades):
        raise ValueError("Unknown rule")
    print(day,len(trades),"verified",flush=True)
    return results


def summarize(data):
    summary=[]
    for name in RULES:
        entries=[r for r in data if r[1]==name]
        net=[r[6] for r in entries]
        baseline=[r[6] for r in data if r[1]=="account23"]
        differences=[a-b for a,b in zip(net,baseline,strict=True)]
        summary.append([name,*[math.fsum(r[i] for r in entries) for i in range(2,8)],
                        sum(v>0 for v in net),sum(net)-max(net),sum(differences),
                        sum(v>1e-8 for v in differences),sum(v< -1e-8 for v in differences)])
    return summary


def run():
    dates=(*FRESH,*DAYS)
    counts=read("gates/counts.csv")
    if sorted((r["day"],r["asset"]) for r in counts)!=sorted((d,a) for d in dates for a in MARKETS):
        raise ValueError("Incomplete panel")
    for r in counts:
        totals=[int(r[k]) for k in ("seen","ready",*("through_"+g for g in GATES))]
        if totals!=sorted(totals,reverse=True) or totals[1]!=sum(int(r[k]) for k in FIELDS[7:]):
            raise ValueError("Non-monotone or inconsistent counts")
    with ProcessPoolExecutor(max_workers=3) as pool:
        groups=list(pool.map(audit_day,dates))
    data=[r for group in groups for r in group]
    save_csv(DEST/"audit.csv","day omitted trades wins gross costs net interrupted",data)
    save_csv(DEST/"summary.csv","omitted trades wins gross costs net interrupted positive_days "
             "net_without_best_day delta better_days worse_days",summarize(data))


if __name__=="__main__":
    run()
