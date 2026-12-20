"""Replay the clock from 81 with strictly pre-decision book information only."""
from collections import defaultdict
from pathlib import Path
import json
import numpy as np
from priority85 import OUT,SPEC,BASE,ASSETS,DATES,proposals,key,known,digest,check,utc
from depth84 import reconstruct,imbalance
from prints81 import (PLAN,TICKET,TRADE,SUMMARY,stamp,simulate,execute,read,save_csv,atomic,lower_priority,
                      compress,bars,tape,compare,inventory,signals)


def masks(p,rows,books):
    support,selected = np.zeros_like(p),np.zeros_like(p)
    evidence = []
    for r in rows:
        t = r["start"]
        check(t==r["at"]-1000,"Wrong book cutoff")
        mode,b = books.get((key(r,"start"),t),("outside",dict(state="outside")))
        state,x = imbalance(b)
        loc = r["d"],r["i"],r["a"]
        if state=="ok":
            check(0<=b["receipt_age"]<=3000,"Future or stale receipt")
            support[loc] = p[loc]
            if x<=0:
                selected[loc] = p[loc]
        evidence.append([r["decision"],r["asset"],mode,state,x,int(selected[loc]>0)])
    return support,selected,evidence


def tapes(rows):
    requests = defaultdict(set)
    for r in rows:
        requests[r["decision"][:10],r["asset"]].add(r["i"])
    cache = {}
    for f in inventory(signals()):
        day,asset = f["day"],f["asset"]
        if (day,asset) not in requests:
            continue
        _,raw = bars(asset,day)
        cache[stamp(day),ASSETS.index(asset)] = raw[:,3].copy(),compress(tape(f,raw),requests[day,asset])
    check(len(cache)==len(requests),"Incomplete archive")
    return cache


def sample(support,selected,rng):
    if np.any((selected>0)&(support<=0)):
        raise ValueError("Selected outside coverage")
    part = np.zeros_like(support)
    for d in np.flatnonzero(selected.max((1,2))>0):
        i,a = np.where(support[d]>0)
        keep = rng.choice(len(i),size=np.count_nonzero(selected[d]),replace=False)
        part[d,i[keep],a[keep]] = support[d,i[keep],a[keep]]
    return part


def evaluate(p,support,selected,cache):
    summary,orders,days = [],[],[]
    for name,panel in (("all",p),("supported",support),("ask",selected)):
        for s in PLAN["scenarios"]:
            acc = simulate(panel,cache,s)
            reduced = simulate(panel,cache,s,sorted(acc.days,key=acc.days.get,reverse=True)[:3])
            summary.append([name,*acc.summary(reduced)])
            orders.extend([name,*r,*detail] for r,detail in zip(acc.trades,acc.details,strict=True))
            days.extend([name,s,utc(d)[:10],v,reduced.days[d]] for d,v in acc.days.items() if p[DATES.searchsorted(d)].max()>0)
            if s=="normal":
                print(*summary[-1],flush=True)
                if name=="ask":
                    benchmark = acc.cash-PLAN["initial_cash"]
    save_csv(OUT/"simulation.csv","arm "+SUMMARY,summary)
    save_csv(OUT/"trades.csv","arm "+TRADE+" entry_px buy_first_us buy_last_us sale_minute sell_first_us sell_last_us",orders)
    save_csv(OUT/"days.csv","arm scenario day net replay_ex3",days)
    rng = np.random.default_rng(SPEC["seed"])
    draws = []
    for j in range(SPEC["draws"]):
        acc = simulate(sample(support,selected,rng),cache,"normal")
        draws.append([j,len(acc.trades),acc.cash-PLAN["initial_cash"],acc.halt])
    save_csv(OUT/"random.csv","trial trades net halt",draws)
    profits = np.array([r[2] for r in draws])
    return dict(beaten=int((profits<benchmark).sum()),median=float(np.median(profits)),mean=float(profits.mean()),
                gates=all(r[-1] for r in summary if r[0]=="ask"))


def main():
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    p,rows = proposals()
    inputs = known(rows)
    check(all(state!="missing" for state,_,_ in inputs.values()),"Missing priority files")
    jobs = defaultdict(set)
    for r in rows:
        jobs[key(r,"start")].add(r["start"])
    support,selected,evidence = masks(p,rows,reconstruct(jobs,inputs,OUT))
    print(len(rows),int((support>0).sum()),int((selected>0).sum()),flush=True)
    cache = tapes(rows)
    previous = {(r["decision"],r["asset"]) for r in read("trades.csv",BASE)
                if r["arm"]=="single" and r["scenario"]=="normal"}
    for r,item in zip(rows,evidence,strict=True):
        trade = execute(cache[int(DATES[r["d"]]),r["a"]],r["i"],TICKET,"normal")
        item.extend([int((r["decision"],r["asset"]) in previous),0. if trade is None else trade[0][7]])
    save_csv(OUT/"signals.csv","decision asset mode state imbalance accepted original_entry fixed_net",evidence)
    results = evaluate(p,support,selected,cache)
    files = ("signals.csv","inventory.csv","simulation.csv","trades.csv","days.csv","random.csv")
    sources = ("plan85.json","priority85.py","filter85.py","depth84.py","paired36.py","plan84.json","prints81.py")
    atomic(OUT/"result.json",json.dumps(dict(spec=SPEC,results=results,files={f:digest(OUT/f) for f in files},
           sources={p:digest(Path(p)) for p in sources}),indent=2))
    print(results)


if __name__=="__main__":
    main()
