"""Reproduce the two hourly studies by consuming each eligible print sequentially."""
import csv
import json
import math
from collections import defaultdict,deque
import numpy as np
from stability99 import ROOT,CONTROL,NAMES,d,s,a,m,tape


def match(x,y):
    m.check(math.isclose(float(x),float(y),abs_tol=1e-7,rel_tol=1e-11),f"Mismatch {x} vs {y}")


def take(side,first,end,cap,share):
    used=got=0.
    last=-1
    for j in range(int(side.boundaries[first]),int(side.boundaries[end])):
        volume=int(side.amount[j+1]-side.amount[j])
        proceeds=int(side.other[j+1]-side.other[j])
        amount=min(share*volume/100000000,cap-used)
        used+=amount
        got+=proceeds/volume*amount
        last=int(side.times[j])//60000000
        if used>=cap:
            break
    return used,got,last


def reprice(market,scenario,minute,cap):
    delay,share,slip=d.o.f.PLAN["scenarios"][scenario]
    fee=d.o.f.PLAN["fee"]
    first=minute+delay
    factor=(1+slip)*(1+fee)
    cost,qty,_=take(market.buy,first,first+1,cap/factor,share)
    if not qty:
        return None
    trigger=minute+60
    for i in range(first,trigger):
        if market.close[i]<=cost/qty*(1-d.o.f.PLAN["stop"]):
            trigger=i+1
            break
    sold,received,last=take(market.sell,trigger+delay,1440,qty,share)
    match(qty,sold)
    fees=(cost*(1+slip)+received*(1-slip))*fee
    friction=(cost+received)*slip
    return dict(paid=cost*factor,gross=received-cost,fees=fees,slip=friction,
                net=received-cost-fees-friction,last=last,trigger=trigger,left=0.)


def records(folder,digests):
    out={}
    for name in ("days","trades"):
        path=folder/(name+".csv")
        m.check(m.digest(path)==digests[name],"Unbound ledger")
        with path.open(newline="") as src:
            rows=defaultdict(deque)
            for r in csv.DictReader(src):
                rows[r["arm"],r["scenario"],r["variant"]].append(r)
            out[name]=rows
    return out


def run():
    first=a.ready94.load(d.ROOT/"result.json")
    second=a.ready94.load(ROOT/"result.json")
    m.check(second["source"]["reports/direction98/result.json"]==m.digest(d.ROOT/"result.json")
            and first["tape"]==m.digest(tape.OUT/"manifest.json"),"Changed results")
    tables=records(d.ROOT,first["files"])
    newer=records(ROOT,{k:second["outputs"][k+".csv"] for k in ("days","trades")})
    for k in tables:
        tables[k].update(newer[k])
    forecasts=s.load("signals",a.ready94.load(d.ROOT/"fit.json"),s.ARMS)
    path=ROOT/"predictions.npz"
    m.check(m.digest(path)==second["signals"],"Changed predictions")
    with np.load(path,allow_pickle=False) as z:
        np.testing.assert_array_equal(z[CONTROL],forecasts["split"])
        m.check(tuple(z["days"])==tape.TEST and tuple(z["assets"])==m.ASSETS
                and np.array_equal(d.CLOCK,z["minutes"]),"Grid changed")
        forecasts.update({k:z[k] for k in NAMES[1:]})
    tape_files=tape.manifest()
    accounts={}
    for arm in forecasts:
        for scenario in d.o.SCENARIOS:
            if arm in s.ARMS:
                report=first["scenarios"][scenario]["arms"][arm]
            else:
                report=second["accounts"][arm]["scenarios"][scenario]["account"]
            for variant in ("standard","ex3"):
                account=report[variant]
                m.check(not account["halt"] and not account["residual"],"Halted path needs separate review")
                key=arm,scenario,variant
                accounts[key]=dict(cash=s.q.INITIAL,orders=0,fills=0,summary=account,
                                   excluded=report["omitted"] if variant=="ex3" else ())
    for j,day in enumerate(tape.TEST):
        cache={}
        for key,state in accounts.items():
            arm,scenario,variant=key
            row=tables["days"][key].popleft()
            m.check(row["day"]==day,"Skipped day")
            cash=state["cash"]
            locked=-1
            if day not in state["excluded"]:
                for t in np.flatnonzero(forecasts[arm][j].max(axis=1)>d.MINIMUM):
                    minute=int(t)*5
                    if minute<=locked:
                        continue
                    asset=m.ASSETS[int(forecasts[arm][j,t].argmax())]
                    if asset not in cache:
                        dst=tape.path(day,asset)
                        cache[asset]=tape.read(dst,day,asset,tape_files[dst.name])
                    budget=min(d.o.f.TICKET,state["cash"]*d.o.f.PLAN["limit"])
                    state["orders"]+=1
                    outcome=reprice(cache[asset],scenario,minute,budget)
                    if outcome is None:
                        continue
                    tx=tables["trades"][key].popleft()
                    m.check((tx["day"],int(tx["minute"]),tx["asset"])==(day,minute,asset),
                            "Wrong entry")
                    match(tx["budget"],budget)
                    for field,value in outcome.items():
                        match(tx[field],value)
                    locked=outcome["last"]
                    state["cash"]+=outcome["net"]
                    state["fills"]+=1
            match(state["cash"]-cash,row["net"])
    for key,state in accounts.items():
        total=state["summary"]
        match(total["net"],state["cash"]-s.q.INITIAL)
        m.check(total["submitted"]==state["orders"] and total["filled"]==state["fills"]
                and not tables["trades"][key] and not tables["days"][key],"Wrong account size")
    m.check(all(not any(rows.values()) for rows in tables.values()),"Surplus rows")
    output=dict(accounts=len(accounts),trades=sum(x["fills"] for x in accounts.values()),
                attempts=sum(x["orders"] for x in accounts.values()),source=m.digest(ROOT/"result.json"),
                script=m.digest(m.BASE/"audit99.py"))
    m.atomic(ROOT/"audit.json",json.dumps(output,indent=2))
    print(output)


if __name__=="__main__":
    m.lower_priority()
    run()
