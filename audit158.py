"""Cross-check all larger accounts and constant-ticket controls using their exported ledgers."""
from collections import defaultdict
import csv
import json
import capacity158 as c
from capacity158 import ROOT,m,e,s,LOAD


def group(file,fields):
    out=defaultdict(dict)
    with (ROOT/file).open(newline="",encoding="utf-8-sig") as src:
        for r in csv.DictReader(src):
            key=tuple(r[k] for k in fields.split())
            m.check(r["day"] not in out[key],"Duplicate clock")
            out[key][r["day"]]=r
    return out


def check_control(control,rows):
    sums=[0.]*4
    for row in rows.values():
        m.check(float(row["ticket"])==control["ticket"] and
                abs(float(row["matched_paid"])-min(control["ticket"],float(row["paid"])))<1e-7,"Wrong cap")
        for i,k in enumerate(("paid","net","matched_paid","matched_net")):
            if i>=2 or row["chosen"]=="True":
                sums[i]+=float(row[k])
    for y,key in zip(sums,("paid","selected","benchmark_paid","benchmark"),strict=True):
        m.check(abs(y-control[key])<1e-7,"Wrong total")
    m.check(abs(sums[0]-sums[2])<.01 and abs(sums[1]-sums[3]-control["difference"])<1e-7,"Not matched")


def run():
    info=LOAD(ROOT/"result.json")
    m.check(info["code"]==c.version() and all(m.digest(ROOT/k)==v for k,v in info["files"].items()),"Drift")
    decisions=s.read()
    fields="window cost limit model kind"
    paths=group("daily.csv",fields)
    orders=group("orders.csv",fields)
    controls=group("controls.csv","cost model")
    count=fills=0
    for sc in e.RULES:
        for model in s.MODELS:
            matched=controls.pop((sc,model))
            submitted=orders["combined",sc,"2000","all","standard"]
            m.check(set(matched)=={d for d,r in submitted.items() if int(r["filled"])},"Missing control")
            for d,r in matched.items():
                m.check(r["chosen"]==str(decisions[d,model]["take"]=="1"),"Wrong retained day")
            check_control(info["diagnostic"][sc][model],matched)
        for w,days in e.prior.WINDOWS.items():
            for cap in c.CAPS:
                for model in s.ARMS:
                    for kind in ("standard","ex3"):
                        key=(w,sc,str(cap),model,kind)
                        stats=info["groups"][w][sc][str(cap)][model][kind]
                        ledger=orders.pop(key)
                        series={d:float(r["net"]) for d,r in paths.pop(key).items()}
                        m.check(list(series)==list(days) and len(ledger)==stats["submitted"],"Wrong calendar")
                        if kind=="standard":
                            skip=sorted(series,key=series.get,reverse=True)[:3]
                            m.check(not stats["omitted"],"Unexpected exclusions")
                        else:
                            m.check(stats["omitted"]==skip,"Exclusion mismatch")
                        cash=10000.
                        n=0
                        for d,v in series.items():
                            row=ledger.get(d)
                            signal=decisions.get((d,"regime" if model=="all" else model))
                            active=signal and (model=="all" or signal["take"]=="1") and d not in stats["omitted"]
                            active=active and (not stats["halt"] or d<=stats["halt"].split()[-1])
                            m.check(bool(row)==bool(active),"Wrong order set")
                            if row:
                                m.check((row["minute"],row["asset"])==(signal["minute"],signal["asset"]) and
                                        abs(float(row["cap"])-min(cap,cap*cash/10000))<1e-7,"Incorrect exposure")
                                n+=int(row["filled"])
                            m.check(abs(v-(float(row["net"]) if row else 0))<1e-7,"Incorrect day")
                            cash+=v
                        m.check(n==stats["filled"] and abs(cash-10000-stats["net"])<1e-7,"Unbalanced")
                        count+=1
                        fills+=n
    m.check(not controls and not paths and not orders and fills==info["checked"],"Extra records")
    audit=dict(accounts=count,checked=fills,source=m.digest(ROOT/"result.json"),audit=m.digest(m.BASE/"audit158.py"))
    print(audit)
    m.atomic(ROOT/"audit.json",json.dumps(audit,indent=2))


if __name__=="__main__":
    run()
