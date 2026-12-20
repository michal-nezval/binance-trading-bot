"""Fixed three-market test, first day of September through November 2026 UTC."""
import argparse
import json
import math
import sqlite3
from concurrent.futures import ProcessPoolExecutor,ThreadPoolExecutor
from contextlib import closing

from dynamic_archive import download,path
from market import stamp
from report import save_csv
from ws_basket_replay import merged,packets
from ws_paper import Forward,MIN,evaluate,qualifies
from ws_replay import OUT,ledger

DAYS=("2026-09-01","2026-10-01","2026-11-01")
MARKETS=("ADA","LINK","DOGE")
MINUTES=1439


def fetch(day):
    for a in MARKETS:
        download((day,a+"USDT"),MINUTES)
        if not path(day,a+"USDT",MINUTES).exists():
            raise OSError(f"{day} {a} not available")


def signals(trial):
    query=f"SELECT t,asset,detail FROM {trial.journal} WHERE action='SIGNAL' ORDER BY id"
    for t,asset,raw in trial.db.execute(query):
        detail=json.loads(raw)
        m=evaluate(detail["history"])
        if (m!=detail["metrics"] or not qualifies(m,trial.pressure)
                or not qualifies(detail["gate"],trial.pressure)
                or detail["history"][-1][0]!=t or detail["book"]["asset"]!=asset):
            raise ValueError("Signal reconstruction failed")
        yield [t,asset,m["fall"],m["bounce"],m["change"],m["sustained"],m["samples"]]


def simulate(day):
    counts={a:[0,0,0] for a in MARKETS}
    last=stamp(day)
    summary,orders,checks=[],[],[]
    with closing(sqlite3.connect(":memory:")) as db:
        pair=Forward(db)
        for r in merged([packets(day,a,MINUTES) for a in MARKETS]):
            t=r.get("received",r["t"])
            if t<last:
                raise ValueError("Out of receipt order")
            last=t
            a=r["asset"]
            if r["type"]=="gap":
                r.setdefault("reason","Snapshot reset")
                counts[a][1]+=1
            else:
                counts[a][0]+=1
            pair.apply(r,t)
            if r["type"]=="book" and pair.main.metrics.get(a):
                counts[a][2]+=1
        if not all(c[0] for c in counts.values()):
            raise ValueError("Empty file")
        for label,trial in (("account23",pair.main),("price_only",pair.control)):
            fills=ledger(trial)
            verified=list(signals(trial))
            summary.append([day,label,trial.updates,trial.gaps,len(verified),len(fills),trial.state["wins"],
                            math.fsum(r[-2] for r in fills),math.fsum(r[-1] for r in fills)])
            orders.extend([day,label,*r] for r in fills)
            checks.extend([day,label,*r] for r in verified)
    print(summary,flush=True)
    return summary,orders,checks,[[day,a,*c] for a,c in counts.items()]


def run():
    with ProcessPoolExecutor(max_workers=3) as pool:
        results=list(pool.map(simulate,DAYS))
    folder=OUT/"holdout"
    folder.mkdir(exist_ok=True,parents=True)
    for i,(name,fields) in enumerate((
        ("days","day rule updates gaps signals trades wins gross_usdt net_usdt"),
        ("trades","day rule asset signal_ms entry_ms exit_signal_ms exit_ms reason cost proceeds gross_usdt net_usdt"),
        ("signals","day rule signal_ms asset fall bounce change sustained samples"),
        ("coverage","day asset books coverage_gaps with_metrics"))):
        save_csv(folder/(name+".csv"),fields,[row for result in results for row in result[i]])


def audit():
    """Rebuild raw books by receipt time and reprice every historical fill."""
    from ws_replay_audit import read,verify,original,check
    from ws_paper import CAPITAL
    trades=read("holdout/trades.csv")
    days=read("holdout/days.csv")
    result=[]
    for day in DAYS:
        rows=[r for r in trades if r["day"]==day]
        books={}
        for a in MARKETS:
            times={int(v) for r in rows if r["asset"]==a for k,v in r.items() if k.endswith("_ms")}
            if times:
                books[a]=original(day,a+"USDT",MINUTES,times)
        for rule in ("account23","price_only"):
            record,=[r for r in days if (r["day"],r["rule"])==(day,rule)]
            gross=net=wins=count=0
            for row in rows:
                if row["rule"]!=rule:
                    continue
                g,n=verify(row,books[row["asset"]],CAPITAL+net)
                gross+=g
                net+=n
                wins+=n>0
                count+=1
            for k,v in zip(("trades","wins","gross_usdt","net_usdt"),(count,wins,gross,net)):
                check(float(record[k]),v)
            result.append([day,rule,count,wins,gross,gross-net,net])
            print(result[-1],flush=True)
    if len(days)!=len(result) or sum(r[2] for r in result)!=len(trades):
        raise ValueError("Unexpected rows")
    save_csv(OUT/"holdout/audit.csv","day rule trades wins gross_usdt costs_usdt net_usdt",result)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--download",action="store_true")
    mode.add_argument("--audit",action="store_true")
    args=parser.parse_args()
    if args.download:
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(fetch,DAYS))
    elif args.audit:
        audit()
    else:
        run()
