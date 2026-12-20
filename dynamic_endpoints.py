"""Compare consecutive and endpoint book confirmation. Offline experiments only."""
import csv
import math
import sqlite3
from contextlib import closing
from dataclasses import replace

from book_dynamics import classify,MINUTE
from daily_policy import SYMBOLS
from dynamic_archive import download
from dynamic_books import books,observed,OFFSETS
from dynamic_results import read
from dynamic_hour import OUT as ROOT
from exits import MARKETS,fill
from market import STEP,HOUR,stamp,utc
from midnight_drill import DB,clone
from midnight_extensions import sample
from midnight_observations import Point,align,first
from report import save_csv

OUT=ROOT/"endpoints"
DAY=stamp("2026-12-19")
START=DAY+12*HOUR
END=START+3*HOUR


def clocks():
    """Freeze real per-asset book and decision offsets once. No account data modified."""
    file=OUT/"clocks.csv"
    if not file.exists():
        with closing(sqlite3.connect(DB.resolve().as_uri()+"?mode=ro",uri=True)) as src,closing(clone(src)) as db:
            times=[r[0] for r in db.execute("SELECT t FROM paper_equity WHERE account=1 AND t BETWEEN ? AND ? ORDER BY t",
                                           (START,END+MINUTE))]
            seq={a:align(times,[Point(*r) for r in db.execute(
                "SELECT t,seq,bid,ask,bid_depth,capacity FROM tape WHERE asset=? AND t BETWEEN ? AND ? ORDER BY t",
                (a,START,END+MINUTE))]) for a in SYMBOLS}
        rows=[]
        for boundary in range(START+STEP,END+1,STEP):
            minutes=[boundary-i*MINUTE for i in (3,2,1,0)]
            picked=[max((t for t in times if m<=t<m+MINUTE),default=None) for m in minutes[:3]]
            picked.append(first(times,boundary,boundary+MINUTE-1))
            if not all(t in seq[a] and m<=seq[a][t].time<m+MINUTE
                       for a in SYMBOLS for m,t in zip(minutes,picked)):
                continue
            for a in SYMBOLS:
                rows.append([boundary,a,*[seq[a][t].time-m for m,t in zip(minutes,picked)],
                             *[t-m for m,t in zip(minutes,picked)]])
        if not rows:
            raise ValueError("No complete observation clocks")
        save_csv(file,"boundary_ms asset b12 b13 b14 b15 t12 t13 t14 t15",rows)
    with file.open(encoding="utf-8-sig") as src:
        rows=list(csv.DictReader(src))
    result={a:{} for a in SYMBOLS}
    for r in rows:
        key=r["boundary_ms"]
        offsets=tuple(int(r[p+str(i)]) for p in ("b","t") for i in range(12,16))
        if not all(0<=v<MINUTE for v in offsets) or key in result[r["asset"]]:
            raise ValueError("Bad clock")
        result[r["asset"]][key]=offsets
    if not rows or len({tuple(items) for items in result.values()})!=1:
        raise ValueError("Unpaired asset clocks")
    for group in result.values():
        for s in OFFSETS:
            group[str(s)]=(s*1000,)*8
    return result


def gates(prior,due,current):
    status=classify(prior,due,current)
    if status=="missing":
        return status,False
    relaxed=prior[2][4]>prior[0][4] and prior[2][3]>=prior[0][3]
    if status=="pass" and not relaxed:
        raise ValueError("Rule nesting failed")
    return status,relaxed


def signals(day,pair,offsets):
    start=stamp(day)
    requested={label:[start+i*MINUTE+v for i,v in enumerate(values[:4],12)]
               for label,values in offsets.items()}
    times=sorted({t for ts in requested.values() for t in ts})
    snapshots={s.time:s for s in books(day,pair,16,times)}
    for label,ts in requested.items():
        pre=[observed(snapshots[t]) for t in ts[:3]]
        for i,row in enumerate(pre):
            row[0]=start+(12+i)*MINUTE+offsets[label][4+i]
        status,relaxed=gates(pre,start+STEP,snapshots[ts[3]])
        yield label,status,relaxed,[x for r in pre for x in r[3:]]


def extensions(fetch=False):
    for past in (True,False):
        plan,_,bars,_,_=sample(past)
        for group in plan:
            t,batch,policy=group[0]
            day=utc(t)[:10]
            if not policy or not day.endswith("-01"):
                continue
            o,=batch
            if fetch:
                download((day,o.pair))
            for mode in MARKETS[:2]:
                values=[]
                for review in (False,True):
                    _,r=fill(bars[o.pair,t],125.,o.capacity,replace(policy,review_loss=review),mode)
                    if r[-1] or r[1]<=0:
                        raise ValueError("Incomplete sale")
                    values.append(r[3]-r[1])
                yield day,o.pair,mode.label,values


def run(fetch=False):
    OUT.mkdir(exist_ok=True,parents=True)
    offsets=clocks()
    existing={(r["day"],r["pair"],r["market"],r["offset"]):r for r in read("monthly")}
    outcomes={(d,p,m):(float(r["net20"]),float(r["hour_only"])) for (d,p,m,k),r in existing.items() if k=="10"}
    panel={key[:2]:"original" for key in outcomes}
    for d,p,m,values in extensions(fetch):
        outcomes[d,p,m]=values
        panel[d,p]="extension"
    if len(panel)!=64 or len(outcomes)!=128:
        raise ValueError("Unexpected coverage")
    checks=[]
    profits=[]
    for (d,p),period in sorted(panel.items()):
        for label,status,relaxed,inputs in signals(d,p,offsets[p[:-4]]):
            strict=status=="pass"
            checks.append([period,d,p,label,status,int(relaxed),*inputs])
            for m in ("normal","thin"):
                base,hour=outcomes[d,p,m]
                if period=="original" and label in ("1","10","30","50"):
                    ref=existing[d,p,m,label]
                    if status!=ref["status"] or float(ref["net22"])!=(hour if strict else 0.):
                        raise ValueError("Prior gate changed")
                for name,accepted,net in (("20",True,base),("22",strict,hour),
                                         ("relaxed",relaxed,hour),("relaxed_no_review",relaxed,base)):
                    profits.append([period,d,p,label,m,name,int(accepted),net if accepted else 0.])
    save_csv(OUT/"gates.csv","period day pair clock strict relaxed bid12 depth12 bid13 depth13 bid14 depth14",checks)
    save_csv(OUT/"trades.csv","period day pair clock market rule accepted net_usdt",profits)
    summary=[]
    for period in ("original","extension"):
        for m in ("normal","thin"):
            for label in offsets[SYMBOLS[0]]:
                for name in ("20","22","relaxed","relaxed_no_review"):
                    group=[r for r in profits if r[0]==period and r[3:6]==[label,m,name]]
                    gains=[r[-1] for r in group if r[-2]]
                    summary.append([period,m,label,name,len(group),len(gains),sum(x>0 for x in gains),
                                    math.fsum(gains),math.fsum(sorted(gains)[:-1])])
                    if label=="10":
                        print(summary[-1])
    save_csv(OUT/"summary.csv","period market clock rule opportunities entries wins net_usdt without_best",summary)


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--download",action="store_true")
    run(parser.parse_args().download)
