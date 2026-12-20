"""Transfer the drop-free rule to four pre-existing full-day single-pair archives."""
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack,closing
import sqlite3

from report import save_csv
from ws_gates import Ablation,Monitor,DEST,MINUTES,packets,ledger
from ws_replay import SAMPLES
from ws_replay_audit import verify,original,check,read,CAPITAL


def simulate(job):
    day,pair=job
    with ExitStack() as stack:
        def db():
            return stack.enter_context(closing(sqlite3.connect(":memory:")))
        trials={k:Ablation(db(),k) for k in ("account23","fall")}
        feed=Monitor(db(),list(trials.values()))
        for r in packets(day,pair[:-4],MINUTES):
            if r["type"]=="gap":
                feed.gap(r["asset"],r["t"],r.get("reason","Snapshot reset"))
            else:
                feed.tick(r,r["received"])
        cases={k:ledger(trial) for k,trial in trials.items()}
        events={t for rows in cases.values() for row in rows for t in row[1:5]}
        books=original(day,pair,MINUTES,events) if events else {}
        totals,orders=[],[]
        for name,rows in cases.items():
            gross=net=wins=interrupted=0
            for row in rows:
                fields="asset signal_ms entry_ms exit_signal_ms exit_ms reason cost proceeds gross_usdt net_usdt"
                g,n=verify(dict(zip(fields.split(),row,strict=True)),books,CAPITAL+net)
                gross+=g
                net+=n
                wins+=n>0
                gap=trials[name].interruptions.count(row[2])
                interrupted+=gap>0
                orders.append([day,name,*row,gap])
            if name=="account23":
                ref,=[r for r in read("summary.csv") if r["day"]==day and r["pair"]==pair and r["rule"]==name]
                check(len(rows),int(ref["trades"]))
                check(net,float(ref["net_usdt"]))
            totals.append([day,pair,name,feed.updates,feed.gaps,len(rows),wins,gross,gross-net,net,interrupted])
        print(day,pair,[(r[2],r[5],round(r[9],3)) for r in totals],flush=True)
        return totals,orders


if __name__=="__main__":
    jobs=[key for key,minutes in SAMPLES if minutes==MINUTES]
    with ProcessPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(simulate,jobs))
    DEST.mkdir(exist_ok=True,parents=True)
    save_csv(DEST/"single.csv","day pair omitted updates gaps trades wins gross costs net interrupted",
             [row for totals,_ in results for row in totals])
    save_csv(DEST/"single_trades.csv","day omitted asset signal_ms entry_ms exit_signal_ms exit_ms "
             "reason cost proceeds gross net exposure_gaps",[row for _,orders in results for row in orders])
