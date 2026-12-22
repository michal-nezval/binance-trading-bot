"""Reprice every stored order from study 81 with integer cumulative trade volumes."""
from collections import defaultdict
import csv
import json

import numpy as np

import fills93 as f
import market92 as m
from audit_fills93 import OUT
from prints81 import OUT as PRIOR,exit_at
from tape71 import bars,tape


def minutes(clock):
    h,i=map(int,clock[-5:].split(":"))
    return h*60+i


def check_order(market,row):
    scenario=row["scenario"]
    delay,share,buy,sell=f.rates(scenario)
    start=minutes(row["decision"])
    first=start+delay
    entry=market.buy.take(first,first+1,float(row["budget"])/buy,share)
    qty=float(entry.got)
    m.check(qty>0,"Missing legacy buy")
    paid=float(entry.used)*buy
    price=float(entry.used)/qty
    trigger,reason=exit_at(market.close,start//15,first,price)
    sale=trigger+delay
    m.check(reason==row["reason"] and sale==int(row["sale_minute"]),"Changed legacy sale")
    fill=market.sell.take(sale,1440,qty,share)
    net=float(fill.got)*sell-paid
    reference=[float(row[k]) for k in ("cost","qty","entry_px","residual","proceeds_before_costs","net")]
    np.testing.assert_allclose([paid,qty,price,qty-float(fill.used),float(fill.got),net],
                               reference,rtol=1e-10,atol=1e-8)
    old=[int(row[k]) for k in ("buy_first_us","buy_last_us","sell_first_us","sell_last_us")]
    new=[int(x) for x in (entry.first_us,entry.last_us,fill.first_us,fill.last_us)]
    return abs(net-reference[-1]),old!=new,old[-1]//f.MINUTE!=new[-1]//f.MINUTE


def run():
    files=("reconcile93.py","fills93.py","tape71.py","plan40.json","intraday40.py","stop79.py")
    version={name:m.digest(m.BASE/name) for name in files}
    meta=json.loads((PRIOR/"result.json").read_text())
    m.check(meta["files"]["trades.csv"]==m.digest(PRIOR/"trades.csv"),"Changed ledger")
    sources=json.loads((PRIOR/"sources.json").read_text())
    m.check(sources["archives"]==m.digest(PRIOR/"archives.csv"),"Changed archives")
    groups=defaultdict(list)
    with (PRIOR/"trades.csv").open(newline="") as src:
        for r in csv.DictReader(src):
            groups[r["decision"][:10],r["asset"]].append(r)
    with (PRIOR/"archives.csv").open(newline="") as src:
        index={(r["day"],r["asset"]):r for r in csv.DictReader(src)}
    differences=[]
    for i,((day,asset),batch) in enumerate(sorted(groups.items()),1):
        _,ref=bars(asset,day)
        market=f.Market(tape(index[day,asset],ref),ref[:,3])
        for r in batch:
            differences.append([r["arm"],r["scenario"],r["decision"],asset,*check_order(market,r)])
        if i%10==0:
            print(i,len(differences),flush=True)
    m.check(len(differences)==701 and len(groups)==79,"Incomplete replay")
    m.check(all(m.digest(m.BASE/k)==v for k,v in version.items()),"Changed accounting")
    OUT.mkdir(exist_ok=True,parents=True)
    m.save_csv(OUT/"legacy.csv","arm scenario decision asset abs_net_delta time_changed minute_changed",differences)
    summary=dict(orders=len(differences),pair_days=len(groups),max_net_error=max(r[4] for r in differences),
                 changed_times=sum(r[5] for r in differences),changed_exit_minutes=sum(r[6] for r in differences))
    m.atomic(OUT/"legacy.json",json.dumps(dict(summary=summary,inputs=version,prior=meta["files"]["trades.csv"],
             digest=m.digest(OUT/"legacy.csv")),indent=2))
    print(summary)


if __name__=="__main__":
    m.lower_priority()
    run()
