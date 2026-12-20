"""Reconstruct observed USDC depth before frozen decisions and at both execution legs."""
from collections import defaultdict
from pathlib import Path
import json
import math
from priority84 import OUT,SPEC,known,ledger,key,allowed,check,digest
from depth66 import (connection,validate_book,target,recoverable,snapshot,price,save_csv,lower_priority,
                     atomic,utc,FIELDS)


def job_at(r,t):
    return key(dict(r,time=t),"time")


def usable_before_break(c,info,details,times):
    # A missing update disables reconstruction from its arrival onward only.
    for data in (info,details):
        if not data.get("breaks") or not recoverable(dict(data,breaks=0)):
            return []
    first = c.execute("""with x as (select *,lag(last_id) over(order by pos) prev_id from msgs)
        select min(rx) from x where kind='update' and (first_id is null or last_id is null
        or first_id>prev_id+1 or last_id<prev_id+1 or last_id<first_id)""").fetchone()[0]
    check(first is not None,"Missing break timestamp")
    return [t for t in times if t*1000000<first]


def get_books(rows,inventory):
    jobs = defaultdict(set)
    for r in rows:
        if allowed(key(r,"start")):
            for label,offsets in (("at",SPEC["context_ms"]),("start",SPEC["offsets_ms"]),("end",SPEC["offsets_ms"])):
                for offset in offsets:
                    t = r[label]+offset
                    jobs[job_at(r,t)].add(t)
    return reconstruct(jobs,inventory,OUT)


def reconstruct(jobs,inventory,out):
    cache,files = {},[]
    with connection() as c:
        for job,times in sorted(jobs.items()):
            state,sha,info = inventory.get(job,("missing",None,{}))
            mode = "missing"
            found = {}
            partial = False
            if sha:
                path = target(*job,quote="USDC")
                verified,ok,details,*_ = validate_book(c,job[:3],path,quote="USDC")
                check(sha==verified,"Bad depth digest")
                mode = "snapshot" if ok and state=="ok" else "excluded"
                if state=="excluded" and recoverable(info) and recoverable(details):
                    mode = "updates"
                if job[1]==0 and any(inventory[(*job[:3],k)][0]!="ok" for k in ("agg","trades")):
                    mode = "unverified_midnight"
                if mode=="excluded":
                    clean = usable_before_break(c,info,details,times)
                    if clean:
                        for j in range(0,len(clean),12):
                            found.update(snapshot(c,path,sorted(clean)[j:j+12],mode="updates"))
                        partial = True
                if mode in ("snapshot","updates"):
                    cutoffs = sorted(times)
                    for j in range(0,len(cutoffs),12):
                        found.update(snapshot(c,path,cutoffs[j:j+12],mode=mode))
            valid = 0
            for t in times:
                b = found.get(t,dict(state=mode))
                if b["state"]=="ok" and not 0<=b["receipt_age"]<=3000:
                    b = dict(state="stale")
                valid += int(b["state"]=="ok")
                cache[job,t] = ("updates" if partial and t in found else mode),b
            files.append([*job,"prefix" if partial else mode,sha,len(times),valid])
    save_csv(out/"inventory.csv","day hour asset kind mode sha requested valid",files)
    return cache


def imbalance(b):
    if b["state"]!="ok":
        return b["state"],None
    depth = SPEC["depth"]
    if min(len(b["bids"]),len(b["asks"]))<depth:
        return "short",None
    bid,ask = [math.fsum(px*q for px,q in b[side][:depth]) for side in ("bids","asks")]
    if not (0<bid<math.inf and 0<ask<math.inf):
        raise ValueError("Invalid book")
    return "ok",(bid-ask)/(bid+ask)


def context(r,cache,full):
    if not allowed(key(r,"start")):
        return "outside",None,None,None
    values = []
    for delta in SPEC["context_ms"]:
        t = r["at"]+delta
        check(t<r["at"],"Future book")
        mode,b = cache[job_at(r,t),t]
        if full and mode!="snapshot":
            return "no_snapshot",None,None,None
        state,x = imbalance(b)
        if state!="ok":
            return state,None,None,None
        values.append(x)
    return "ok",*values,values[-1]-values[0]


def evaluate(rows,cache):
    contexts,orders,summary,stats = [],[],[],[]
    for full,label in ((True,"snapshot"),(False,"with_updates")):
        usable,paired = [],[]
        for r in rows:
            net = float(r["net"])
            prefix = [label,r["decision"],r["asset"],net]
            state,early,late,change = context(r,cache,full)
            contexts.append([*prefix,state,early,late,change])
            if state=="ok":
                usable.append((r["decision"][:10],net,late,change))
            cases = [price(r,cache,d,float(r["cost"]),not full) for d in SPEC["offsets_ms"]]
            common = all(s=="ok" for s,_ in cases)
            if common:
                paired.append((net,cases))
            for d,(s,f) in zip(SPEC["offsets_ms"],cases):
                orders.append([*prefix,d,s,int(common),*[f.get(k) for k in FIELDS]])
        for i,d in enumerate(SPEC["offsets_ms"]):
            summary.append([label,d,len(paired),sum(v for v,_ in paired) if paired else None,
                            sum(c[i][1]["net"] for _,c in paired) if paired else None])
        for j,name in ((3,"change"),(2,"level")):
            for positive in (True,False):
                subset = [r for r in usable if (r[j]>0)==positive]
                profits = [r[1] for r in subset]
                stats.append([label,name,int(positive),len({r[0] for r in subset}),len(profits),
                              sum(v>0 for v in profits),sum(profits) if profits else None,
                              sum(profits)/len(profits) if profits else None])
    save_csv(OUT/"context.csv","mode decision asset net81 state early late change",contexts)
    save_csv(OUT/"orders.csv","mode decision asset net81 offset_ms state common "+" ".join(FIELDS),orders)
    save_csv(OUT/"summary.csv","mode offset_ms count net81 net_book",summary)
    save_csv(OUT/"signals.csv","mode variable positive days trades wins net81 mean",stats)
    print(summary,stats,flush=True)


def main():
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    rows = ledger()
    inputs = known(rows)
    check(all(state!="missing" for state,_,_ in inputs.values()),"Missing priority files")
    evaluate(rows,get_books(rows,inputs))
    sources = ("plan84.json","priority84.py","depth84.py","depth66.py","paired36.py","history24.py","liquidity.py")
    files = ("inventory.csv","context.csv","orders.csv","summary.csv","signals.csv")
    atomic(OUT/"result.json",json.dumps(dict(spec=SPEC,rows=len(rows),available=sum(allowed(key(r,"start")) for r in rows),
           sources={p:digest(Path(p)) for p in sources},files={f:digest(OUT/f) for f in files}),indent=2))


if __name__=="__main__":
    main()
