"""Verify archived monthly replay coverage and quantify the effect of unequal arrival times."""
from collections import Counter, defaultdict
import csv
from decimal import Decimal
import hashlib
import json
from statistics import median

from anchor32 import OUT, ROOT, SYMBOLS, MONTHS, HOUR, STEP, FIELDS, reference, stamp, atomic


def check(condition, message):
    if not condition:
        raise ValueError(message)


def read(name,keys):
    with (OUT/name).open(encoding="utf-8",newline="") as src:
        records = {}
        for r in csv.DictReader(src):
            key=tuple(r[k] for k in keys)
            check(key not in records,"Duplicate record")
            records[key]=r
    return records


def main():
    chains=read("chains.csv",("day","symbol"))
    rows=read("replay.csv",("seed_day","symbol","cutoff_ms"))
    checks=read("checks.csv",("day","symbol","minute"))
    check(set(chains)=={(d,s) for d in MONTHS for s in SYMBOLS},"Incomplete source grid")
    coverage=Counter()
    differences=Counter()
    by_hour=defaultdict(Counter)
    leads=[]
    for (day,s),meta in chains.items():
        length=int(meta["candidate_hours"])
        if length==0:
            continue
        start=stamp(day)
        ref,_=reference(day,s,set())
        for n in range(1,12*length+1):
            cut=start+n*STEP
            r=rows.pop((day,s,str(cut)))
            state=r["state"]
            values=[r[k] for k in FIELDS[4:]]
            coverage[state]+=1
            by_hour[(n-1)//12][state]+=1
            if state=="ok":
                check(0<cut*10**6-int(r["receipt_ns"])<=3*10**9,"Late or stale receipt")
                check(0<=cut-int(r["event_ms"])<=3000,"Late or stale event")
                levels=tuple(map(Decimal,values))
                check(all(x.is_finite() and x>0 for x in levels),"Invalid level")
                prices=levels[2::4][::-1]+levels[0::4]
                check(all(x<y for x,y in zip(prices,prices[1:])),"Crossed, unsorted or duplicate")
            else:
                check(not any(values),"Unverified levels present")
            if n>2*HOUR//STEP:
                continue
            verified=checks.pop((day,s,str(n*5)))
            if state!="ok" or cut not in ref:
                check(verified["by_receipt"]==(state if state!="ok" else "no_reference"),"Coverage conflict")
                continue
            benchmark=ref[cut]
            check((levels==benchmark)==(verified["by_receipt"]=="match"),"Reference conflict")
            if levels==benchmark:
                differences["identical"]+=1
            elif levels[0]!=benchmark[0] or levels[2]!=benchmark[2]:
                differences["best_price_changed"]+=1
            elif levels[::2]!=benchmark[::2]:
                differences["deeper_price_changed"]+=1
            else:
                differences["amounts_only"]+=1
            if verified["by_event"]=="match":
                leads.append(int(verified["tardis_minus_local_us"]))
    check(not rows and not checks,"Unexpected rows")
    paths=[ROOT/(day+".ndjson") for day in MONTHS]
    paths.extend(ROOT/(day+"-"+s+".csv.gz") for day in MONTHS for s in SYMBOLS)
    paths.extend(OUT/f for f in ("chains.csv","replay.csv","checks.csv"))
    result=dict(coverage=coverage,by_hour=by_hour,receipt_differences=differences,
                median_receipt_delta_us=median(leads) if leads else None,
                sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})
    atomic(OUT/"audit.json",json.dumps(result,indent=2))
    print(coverage,differences,result["median_receipt_delta_us"])


if __name__=="__main__":
    main()
