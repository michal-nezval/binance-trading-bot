"""Verify day-weighted training by augmented least squares and orders from untrimmed ZIPs."""
from collections import Counter,defaultdict,deque
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import json
import numpy as np
from audit72 import verify
from tape71 import bars,inventory,TICKET
from continuation75 import (TARGETS,POLICIES,OUT,FEATURES,DAY,DATES,ASSETS,PLAN,read,check,compare,atomic,
                            save_csv,stamp,utc,digest,minute,lower_priority,folds)
from source71 import original


def retrain():
    rows = read("examples.csv",OUT)
    forecast = {(r["method"],r["decision"],r["asset"]):[float(r["pred_"+v]) for v in TARGETS]
                for r in read("predictions.csv",OUT)}
    checked = set()
    for mode in ("market","up"):
        part = [r for r in rows if r["method"]==mode]
        t = np.array([stamp(r["decision"][:10]) for r in part])
        x = np.array([[float(r[k]) for k in FEATURES] for r in part])
        y = np.array([[float(r["single"]),float(r["take_net"])-float(r["wait_net"])] for r in part])
        np.testing.assert_allclose(y[:,1],[float(r["advantage"]) for r in part],atol=1e-10)
        for _,start,stop in folds():
            idx = np.flatnonzero(t<start-DAY)
            counts = Counter(t[idx])
            w = np.array([1/counts[date] for date in t[idx]])
            center = np.average(x[idx],axis=0,weights=w)
            std = np.sqrt(np.average((x[idx]-center)**2,axis=0,weights=w))
            z = np.clip((x-center)/np.where(std<1e-10,1.,std),-4.,4.)
            design = np.column_stack((np.ones(len(t)),z))
            penalty = np.eye(design.shape[1])[1:]*np.sqrt(len(counts))
            matrix = np.vstack((design[idx]*np.sqrt(w[:,None]),penalty))
            outcome = np.vstack((y[idx]*np.sqrt(w[:,None]),np.zeros((len(FEATURES),2))))
            beta = np.linalg.lstsq(matrix,outcome,rcond=None)[0]
            for i in np.flatnonzero((t>=start)&(t<stop)):
                k = mode,part[i]["decision"],part[i]["asset"]
                np.testing.assert_allclose(design[i]@beta,forecast[k],atol=1e-9,rtol=0.)
                checked.add(k)
    check(set(forecast)==checked,"Missing predictions")
    return forecast


def available(p,daybars,mode,s):
    latency = PLAN["scenarios"][s][0]
    for d,i in np.argwhere(p.max(2)>0):
        begin = 15*int(i)
        k = int(p[d,i].argmax())
        now = utc(int(DATES[d])+begin*60000)
        pair = now[:10],ASSETS[k]
        prior,m = daybars[pair]
        first = begin+latency
        if mode=="up":
            base = m[begin-1,3] if begin else prior
            ix = np.arange(begin,begin+15)
            moves = m[ix,3]-base
            hits = np.flatnonzero((np.abs(moves)>=base*.003-1e-12*base)&(m[ix,6]>0))
            if not len(hits) or moves[hits[0]]<0:
                continue
            first = begin+int(hits[0])+1+latency
            if first>=begin+15:
                continue
        yield now,pair,first,p[d,i,k]


def main():
    lower_priority()
    result = json.loads((OUT/"result.json").read_text())
    check(result["code"]==digest(Path("continuation75.py")),"Stale code")
    for name,h in result["files"].items():
        check(digest(OUT/name)==h,"Changed results")
    forecast = retrain()
    p = original()
    archives = {(r["day"],r["asset"]):r for r in inventory(p)}
    daybars = {}
    for k in archives:
        prior,raw = bars(k[1],k[0])
        daybars[k] = prior,raw.copy()
    keys = {(m,name,s) for m in ("market","up") for name in POLICIES for s in PLAN["scenarios"]}
    summaries = read("simulation.csv",OUT)
    key = lambda r:(r["method"],r["policy"],r["scenario"])
    check(set(map(key,summaries))==keys and len(summaries)==len(keys),"Missing runs")
    ledger,jobs,days = defaultdict(deque),defaultdict(list),defaultdict(list)
    for r in read("trades.csv",OUT):
        ledger[key(r)].append(r)
    for r in read("days.csv",OUT):
        days[key(r)].append(r)
    for row in summaries:
        mode,policy,s = k = key(row)
        orders = ledger[k]
        compare(len(orders),row["trades"])
        check(not row["halt"] and not row["reduced_halt"],"Halted scenario requires review")
        previous,cash,missed = "",PLAN["initial_cash"],0
        by_day = defaultdict(float)
        for when,pair,first,score in available(p,daybars,mode,s):
            prediction = forecast[mode,when,pair[1]]
            if when<=previous or (policy!="base" and prediction[TARGETS.index(policy)]<=0):
                continue
            if daybars[pair][1][first,7]==0:
                missed += 1
                continue
            trade = orders.popleft()
            check((trade["decision"],trade["asset"])==(when,pair[1]),"Incorrect timing")
            compare(minute(trade["entry"]),first)
            compare(trade["forecast_bp"],score)
            compare(trade["budget"],min(TICKET,cash*PLAN["limit"]))
            for label,v in zip(TARGETS,prediction):
                compare(trade["pred_"+label],v)
            jobs[pair].append((dict(trade,method=mode+"-"+policy),first))
            previous = trade["last_attempt"]
            cash += float(trade["net"])
            by_day[pair[0]] += float(trade["net"])
        check(not orders,"Extra trades")
        compare(missed,row["missed"])
        compare(cash-PLAN["initial_cash"],row["net"])
        compare(len(by_day),row["days"])
        np.testing.assert_array_equal([stamp(r["day"]) for r in days[k]],DATES)
        compare(sum(float(r["replay_ex3"]) for r in days[k]),row["ex3"])
        compare(sum(v for d,v in by_day.items() if d>="2026-01-01"),row["net_2026"])
        for day in days[k]:
            compare(day["net"],by_day[day["day"]])
    costs = defaultdict(list)
    with ProcessPoolExecutor(max_workers=3) as pool:
        for verified in pool.map(verify,[(archives[pair],req) for pair,req in jobs.items()]):
            for label,s,*values in verified:
                costs[(*label.split("-"),s)].append(values)
    rows = []
    for row in summaries:
        batch = costs[key(row)]
        compare(len(batch),row["trades"])
        sums = np.array(batch).reshape(-1,4).sum(0)
        compare(sums[-1],row["net"])
        rows.append([*key(row),len(batch),*sums])
    save_csv(OUT/"costs.csv","method policy scenario trades gross fees slippage net",rows)
    info = dict(confirmed=sum(map(len,costs.values())),archives=len(jobs),accounts=len(keys),
                predictions=len(forecast),result=digest(OUT/"result.json"),code=digest(Path(__file__)))
    atomic(OUT/"audit.json",json.dumps(info,indent=2))
    print(info)


if __name__=="__main__":
    main()
