"""Reprice single-fill historical trades from original L2 files, without Trial."""
import csv
import gzip
import math
from collections import defaultdict

from dynamic_archive import path
from dynamic_books import books
from report import save_csv
from ws_replay import OUT,SAMPLES
from ws_paper import BUY,SELL,MIN,DAY,CAPITAL,LIMIT


def original(day,pair,minutes,events):
    received={}
    with gzip.open(path(day,pair,minutes),"rt",encoding="ascii",newline="") as src:
        rows=csv.reader(src)
        next(rows)
        for r in rows:
            t=int(r[2])//1000
            if t in events and r[4]=="false":
                received.setdefault(t,int(r[3]))
                if len(received)==len(events):
                    break
    if received.keys()!=events:
        raise ValueError("Missing exchange event")
    keys=sorted(events,key=received.get)
    # Half a microsecond after the complete message, before the next possible row.
    times=[(received[k]+.5)/1000 for k in keys]
    return dict(zip(keys,books(day,pair,minutes,times),strict=True))


def fill(levels,amount,buy):
    total=0.
    for price,size in levels[:5]:
        take=min(amount,size*price if buy else size)
        total+=take/price if buy else take*price
        amount-=take
        if amount<=1e-12:
            return total
    raise ValueError("Cannot verify as a single fill")


def check(a,b):
    if not math.isclose(a,b,abs_tol=1e-8,rel_tol=0):
        raise ValueError((a,b))


def verify(row,snaps,cash,*,early=None):
    sig,entry,decision,exit_time=[int(row[k]) for k in ("signal_ms","entry_ms","exit_signal_ms","exit_ms")]
    a,b,c,d=[snaps[t] for t in (sig,entry,decision,exit_time)]
    if not (a.time<b.time<c.time<d.time and 1000<=entry-sig<=5000 and
            entry<decision and exit_time-decision>=1000):
        raise ValueError("Noncausal fill")
    cost=float(row["cost"])
    if not 10*BUY<=cost<=cash*LIMIT+1e-8:
        raise ValueError("Invalid budget")
    amount=cost/BUY
    qty=fill(b.asks,amount,True)
    deadline=min(entry+60*MIN,(entry//DAY+1)*DAY-5*MIN)
    reason=("Stop-loss" if c.bids[0][0]<=amount/qty*.992 else
            "Cíl" if fill(c.bids,qty,False)*SELL>=cost*1.015 else
            "Časový limit" if decision>=deadline else None)
    if not reason and early is not None and c.bids[0][0]<early[0]:
        reason=early[1]
    if reason!=row["reason"]:
        raise ValueError("Exit does not match book")
    value=fill(d.bids,qty,False)
    net=value*SELL-cost
    check(value*SELL,float(row["proceeds"]))
    check(value-amount,float(row["gross_usdt"]))
    check(net,float(row["net_usdt"]))
    return value-amount,net


def read(name):
    with (OUT/name).open(encoding="utf-8-sig",newline="") as file:
        return list(csv.DictReader(file))


def run():
    groups=defaultdict(list)
    for row in read("trades.csv"):
        groups[row["day"],row["asset"]+"USDT"].append(row)
    summary=read("summary.csv")
    result=[]
    rules=("account23","price_only")
    if len(summary)!=len(SAMPLES)*len(rules) or not groups.keys()<=dict(SAMPLES).keys():
        raise ValueError("Unexpected coverage")
    for (day,pair),minutes in SAMPLES:
        rows=groups[day,pair]
        events={int(v) for r in rows for k,v in r.items() if k.endswith("_ms")}
        snaps=original(day,pair,minutes,events) if rows else {}
        for rule in rules:
            info,=[s for s in summary if (s["day"],s["pair"],s["rule"])==(day,pair,rule)]
            gross=net=wins=count=0
            for r in rows:
                if r["rule"]!=rule:
                    continue
                g,n=verify(r,snaps,CAPITAL+net)
                gross+=g
                net+=n
                wins+=n>0
                count+=1
            for key,actual in zip(("minutes","trades","wins","gross_usdt","net_usdt"),
                                  (minutes,count,wins,gross,net)):
                check(actual,float(info[key]))
            result.append([day,pair,rule,int(info["gaps"]),count,wins,gross,gross-net,net])
        if rows:
            print(day,pair,len(rows),"verified")
    if sum(r[4] for r in result)!=sum(map(len,groups.values())):
        raise ValueError("Unknown rule")
    save_csv(OUT/"audit.csv","day pair rule gaps trades wins gross_usdt costs_usdt net_usdt",result)
    for rule in rules:
        for clean in (False,True):
            part=[r for r in result if r[2]==rule and (not clean or not r[3])]
            print(rule,len(part),[math.fsum(r[i] for r in part) for i in range(4,9)])


if __name__=="__main__":
    run()
