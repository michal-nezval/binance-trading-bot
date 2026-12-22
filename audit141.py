"""Verify ledger exports and replay the motivating order with identical budget."""
from collections import defaultdict
import csv
import json
import score141 as z
from score141 import p,e,m,ROOT,LOAD


def fixed():
    case=LOAD(m.BASE/"reports/isolated140/audit.json")["worst"]
    d,t,asset=key=case["day"],case["minute"],case["asset"]
    book=e.r.tape.read(d,asset,e.r.tape.manifest())
    rule=e.RULES["normal"]
    base=p.check.checked(book,case["paid"],rule,"hour",key,{},None)
    e.match(base.net,case["net"])
    first=p.breach(book.sell,base)
    out={}
    for arm in p.ARMS:
        tx,meta=p.simulate(book,base,rule,first,arm)
        m.check(tx.paid==case["paid"] and tx.qty==base.qty and not tx.left,"Changed entry")
        out[arm]=dict(trigger_us=meta[0],available_us=meta[1],first_us=tx.sell_first,last_us=tx.sell_last,
                      vwap=tx.price+tx.gross/tx.qty,net=tx.net,return_pct=100*tx.net/tx.paid)
    return dict(day=d,asset=asset,minute=t,paid=base.paid,qty=base.qty,scenarios=out)


def run():
    report=LOAD(ROOT/"result.json")
    m.check(report["code"]==z.version() and all(m.digest(ROOT/k)==v for k,v in report["files"].items()),
            "Changed trial")
    rows=defaultdict(dict)
    key=lambda r:tuple(r[k] for k in ("cohort","window","scenario","arm"))
    with (ROOT/"trades.csv").open(newline="") as src:
        for r in csv.DictReader(src):
            group=key(r)
            arm=group[-1]
            day=r["day"]
            m.check(day not in rows[group],"Duplicate trade")
            rows[group][day]=r
            when,sale,start,finish=[int(r[k]) for k in ("trigger_us","sale_us","sell_first","sell_last")]
            initial,normal=[int(r[k]) for k in ("original_trigger_us","original_sale_us")]
            tick=int(r["tick"])
            m.check(when<=initial and when<sale<=normal and (when<initial)==bool(tick),"Invalid trigger")
            if tick:
                m.check(arm.startswith("tick") and r["reason"]=="risk","Wrong trigger origin")
            delay=normal-initial
            if r["reason"]=="risk" and arm in p.DELAYS:
                delay=p.DELAYS[arm]*p.SEC
            m.check(sale-when==delay and (start==-1 or sale<=start<=finish<p.END),"Invalid timing")
            e.match(float(r["net"])-float(r["original_net"]),float(r["difference"]))
    daily=defaultdict(dict)
    with (ROOT/"daily.csv").open(newline="") as src:
        for r in csv.DictReader(src):
            group=key(r)
            d=r["day"]
            m.check(d not in daily[group],"Repeated date")
            v=daily[group][d]=float(r["net"])
            e.match(v,float(rows[group].get(d,{}).get("net",0)))
    checked=0
    for cohort,groups in report["groups"].items():
        for win,scenarios in groups.items():
            for sc,section in scenarios.items():
                for arm,stats in section["arms"].items():
                    group=(cohort,win,sc,arm)
                    pnl=daily[group]
                    m.check(tuple(pnl)==tuple(z.WINDOWS[win]) and len(rows[group])==stats["filled"],
                            "Incomplete calendar")
                    e.match(sum(pnl.values()),stats["net"])
                    e.match(sum(sorted(pnl.values())[:5]),stats["worst5"])
                    m.check(sum(int(r["changed"]) for r in rows[group].values())==stats["changed"],"Changed count")
                    checked+=len(rows[group])
    m.check(checked==report["checked"] and len(daily)==len(rows),"Missing account")
    audit=dict(source=m.digest(ROOT/"result.json"),code=m.digest(m.BASE/"audit141.py"),
               accounts=len(daily),trades=checked,fixed=fixed())
    m.atomic(ROOT/"audit.json",json.dumps(audit,allow_nan=False,indent=2))
    print(audit)


if __name__=="__main__":
    run()
