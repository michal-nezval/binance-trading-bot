"""Verify independent ranking, fill-ledger reconstruction and attribution to shared calendar dates."""
from collections import defaultdict
import csv
import json
import statistics
import score145 as z
from score145 import g,ROOT,m,DAYS,e,load


def read(name):
    with (ROOT/name).open(newline="") as src:
        for r in csv.DictReader(src):
            yield (r["scenario"],r["arm"],r["tag"]),r


def run():
    report=load(ROOT/"result.json")
    m.check(report["code"]==z.version() and all(m.digest(ROOT/k)==v for k,v in report["files"].items()),
            "Changed trial")
    assets=g.s.selection()
    selection=load(ROOT/"selection.json")
    ranking={}
    for info in selection["rows"]:
        if info["status"]!="eligible":
            continue
        _,bars=g.s.bars(info["asset"],g.s.RANK)
        ranking[info["asset"]]=statistics.median(sum(day[:,5]) for day in bars)
    m.check(assets==sorted(ranking,key=lambda a:(-ranking[a],a))[:8],"Changed ranking")
    events,_=g.read()
    trades={}
    for key,r in read("orders.csv"):
        k=key,r["day"]
        m.check(k not in trades,"Multiple attempts")
        trades[k]=r
    pnl=defaultdict(dict)
    for k,r in read("daily.csv"):
        m.check(r["day"] not in pnl[k],"Duplicate day")
        pnl[k][r["day"]]=float(r["net"])
    count=0
    for key,rows in pnl.items():
        sc,arm,tag=key
        kind,_=z.ARMS[arm]
        stats=report["groups"][sc]["arms"][arm][tag]
        cash=e.q.INITIAL
        paid=0
        n=0
        m.check(tuple(rows)==DAYS,"Incomplete days")
        for d,net in rows.items():
            r=trades.pop((key,d),None)
            allowed=[(t,int(source=="new"),asset) for source,(t,asset) in events.get(d,{}).items()
                     if kind in (source,"either")]
            if not allowed or d in stats["omitted"] or stats["halt"] and d>stats["halt"][-10:]:
                m.check(not r and not net,"Unplanned trade")
                continue
            t,_,k=min(allowed)
            m.check((t,k)==(int(r["minute"]),r["asset"]),"Wrong allocation")
            e.match(float(r["cap"]),min(500,cash*.05))
            e.match(net,float(r["net"]))
            cash+=net
            paid+=float(r["paid"])
            n+=int(r["filled"])
        e.match(cash-e.q.INITIAL,stats["net"])
        e.match(paid,stats["paid"])
        m.check(stats["filled"]==n,"Missing fills")
        count+=n
    m.check(not trades and len(pnl)==72 and count==report["checked"],"Missing simulation")
    attribution={}
    for sc in e.RULES:
        blocks=defaultdict(list)
        for day,g0 in events.items():
            if "new" not in g0:
                continue
            tag="additional" if "original" not in g0 else "simultaneous" if g0["new"][0]==g0["original"][0] else "shared"
            original,new,either=[pnl[sc,k+"_learned","standard"][day] for k in ("original","new","either")]
            blocks[tag].append((new,either-original))
        attribution[sc]={k:dict(days=len(v),standalone=sum(r[0] for r in v),increment=sum(r[1] for r in v))
                         for k,v in blocks.items()}
    content=dict(source=m.digest(ROOT/"result.json"),code=m.digest(m.BASE/"audit145.py"),accounts=len(pnl),
                 checked=count,effects=attribution,storage=sum(k.stat().st_size for k in g.s.CACHE.iterdir()))
    m.atomic(ROOT/"audit.json",json.dumps(content,indent=2,allow_nan=False))
    print(attribution["normal"],attribution["combined_stress"])


if __name__=="__main__":
    run()
