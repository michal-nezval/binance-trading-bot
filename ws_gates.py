"""Leave one condition out of account 23 at a time. Offline L2 replay."""
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack,closing
import csv
import math
import sqlite3

from report import save_csv
from ws_basket_replay import merged,packets
from ws_bounce import DAYS,FRESH,FOLDER,MARKETS,MINUTES,Feed
from ws_paper import DAY,MIN,Trial,conditions
from ws_replay import ledger,OUT

DEST=OUT/"gates"
GATES=("fall","low","high","rising","pressure")
RULES=("account23",*GATES)


class Ablation(Trial):
    def __init__(self,db,skip):
        super().__init__(db,paired=True)
        self.skip=skip
        self.interruptions=[]

    def matches(self,m):
        if self.skip=="account23":
            return super().matches(m)
        if not m:
            return False
        flags=conditions(m)
        flags.pop(self.skip)
        return all(flags.values())


class Monitor(Feed):
    def __init__(self,db,trials):
        super().__init__(db,trials)
        self.last={}
        self.counts=defaultdict(Counter)

    def decide(self,r):
        a,t=r["asset"],r["t"]
        if self.last.get(a)!=t//5000 and t%DAY<DAY-65*MIN:
            self.last[a]=t//5000
            c=self.counts[a]
            c["seen"]+=1
            m=self.metrics.get(a)
            if m:
                c["ready"]+=1
                flags=conditions(m)
                failed=[k for k in GATES if not flags[k]]
                c["pass" if not failed else "only_"+failed[0] if len(failed)==1 else "multiple"]+=1
                for k in GATES:
                    if not flags[k]:
                        break
                    c["through_"+k]+=1
        super().decide(r)


FIELDS=("seen","ready",*("through_"+g for g in GATES),"pass",*("only_"+g for g in GATES),"multiple")


def verify(day,name,trades):
    if name=="account23":
        path,rule=FOLDER/"trades.csv","account23"
    elif name=="pressure" and day in DAYS:
        path,rule=OUT/"holdout/trades.csv","price_only"
    else:
        return
    with path.open(encoding="utf-8-sig",newline="") as src:
        rows=[list(r.values())[2:12] for r in csv.DictReader(src) if r["day"]==day and r["rule"]==rule]
    if rows!=[list(map(str,t)) for t in trades]:
        raise ValueError(f"{day} {rule} does not match the saved ledger")


def simulate(day):
    with ExitStack() as stack:
        def db():
            return stack.enter_context(closing(sqlite3.connect(":memory:")))
        trials={k:Ablation(db(),k) for k in RULES}
        feed=Monitor(db(),list(trials.values()))
        for r in merged([packets(day,a,MINUTES) for a in MARKETS]):
            if r["type"]=="gap":
                feed.gap(r["asset"],r["t"],r.get("reason","Snapshot reset"))
            else:
                feed.tick(r,r["received"])
        counts,results,orders=[],[],[]
        for a in MARKETS:
            c=feed.counts[a]
            if not c["ready"] or c["pass"]!=c["through_pressure"] or (
                    c["ready"]!=c["pass"]+c["multiple"]+sum(c["only_"+k] for k in GATES)):
                raise ValueError("Invalid counts")
            counts.append([day,a,*[c[k] for k in FIELDS]])
        for name,trial in trials.items():
            trades=ledger(trial)
            verify(day,name,trades)
            signals=trial.db.execute("SELECT COUNT(*) FROM journal WHERE action='SIGNAL'").fetchone()[0]
            results.append([day,name,signals,len(trades),trial.state["wins"],math.fsum(t[-2] for t in trades),
                            math.fsum(t[-1] for t in trades)])
            orders.extend([day,name,*t,trial.interruptions.count(t[2])] for t in trades)
        print(day,[(r[1],r[3],round(r[-1],3)) for r in results],flush=True)
        return counts,results,orders


def run():
    with ProcessPoolExecutor(max_workers=3) as pool:
        data=list(pool.map(simulate,(*FRESH,*DAYS)))
    DEST.mkdir(exist_ok=True,parents=True)
    for i,(name,header) in enumerate((
            ("counts","day asset "+" ".join(FIELDS)),
            ("days","day omitted signals trades wins gross net"),
            ("trades","day omitted asset signal_ms entry_ms exit_signal_ms exit_ms reason cost proceeds gross net exposure_gaps"))):
        save_csv(DEST/(name+".csv"),header,[row for group in data for row in group[i]])


if __name__=="__main__":
    run()
