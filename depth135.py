"""Descriptive cross-check of tick simulation against top-five levels at decision instants."""
import csv
import json
import numpy as np
import book94 as book
from depth108 import levels
from execution135 import ROOT,m,a,prior,SIZES


def sweep(raw,budget,buy):
    if levels(raw) is None:
        return None
    col=0 if buy else 2
    pairs=raw.reshape(5,4)[:,col:col+2]
    base=quote=0.
    for price,qty in pairs:
        take=min(qty,(budget-quote)/price if buy else budget-base)
        base+=take
        quote+=price*take
        if (quote if buy else base)>=budget*(1-1e-12):
            break
    return dict(full=bool((quote if buy else base)>=budget*(1-1e-12)),base=float(base),
                quote=float(quote),price=float(quote/base))


def run():
    path=ROOT/"orders.csv"
    m.check(a.ready94.load(ROOT/"result.json")["files"][path.name]==m.digest(path),"Wrong trades")
    with path.open(newline="") as src:
        rows=[t for t in csv.DictReader(src) if (t["window"],t["arm"],t["scenario"],t["sample"])==
              ("prints","learned","normal","standard")]
    a.ready94.book_inputs()
    days,source,edits=book.plans(False)
    cache={}
    summary={}
    records=[]
    for size in SIZES:
        group=[t for t in rows if int(t["size"])==size]
        m.check(len(group)==20 and all(t["filled"]=="True" for t in group),"Unexpected orders")
        counters=dict(orders=len(group),entry_known=0,exit_known=0,both_known=0,entry_full=0,exit_full=0,both_full=0)
        for t in group:
            key=t["day"],t["asset"]
            if key not in cache:
                cache[key]=book.merge(*key,source[key],edits[key])[0]
            panel=cache[key]
            minute=int(t["minute"])
            end=minute+int(t["age"])
            entry=sweep(panel[minute//5-1],float(t["cap"]),True)
            exit=sweep(panel[end//5-1],float(t["qty"]),False) if end%5==0 else None
            for label,fill in (("entry",entry),("exit",exit)):
                if fill:
                    counters[label+"_known"]+=1
                    counters[label+"_full"]+=int(fill["full"])
            if entry and exit:
                counters["both_known"]+=1
                counters["both_full"]+=int(entry["full"] and exit["full"])
            records.append((size,*key,minute,end,
                            *(entry[k] if entry else "" for k in ("full","quote","price")),
                            *(exit[k] if exit else "" for k in ("full","base","price"))))
        summary[size]=counters
    file=ROOT/"depth.csv"
    m.save_csv(file,"size day asset minute trigger ask_full ask_quote ask_vwap bid_full bid_qty bid_vwap",records)
    m.atomic(ROOT/"depth.json",json.dumps(dict(summary=summary,sha=m.digest(file),orders=m.digest(path),
        code=m.digest(m.BASE/"depth135.py"),book=m.digest(m.BASE/"book94.py")),indent=2))
    print(summary)


if __name__=="__main__":
    m.lower_priority()
    run()
