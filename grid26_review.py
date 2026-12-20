"""Reproduce the original and new portfolio over exactly the same calendar days."""
from concurrent.futures import ProcessPoolExecutor
import csv
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from grid26 import rank,OUT
from grid26_data import ROOT,fingerprint
from waves26 import (ASSETS,FRICTION,DAY,MINUTE,BUFFER,FEE,CAPITAL,lower_priority,
                     prepare_month,months,utc,save_csv,atomic,stats,simulate,swing)


def retracement(raw,events):
    """Track only the highest-ranked candidate until the next scheduled decision."""
    out = []
    seen = set()
    for i,a in events:
        if i in seen:
            continue
        seen.add(i)
        threshold = raw[a,i,3]*(1-2*(FEE+BUFFER))
        # A low touch is insufficient. Require a completed, traded minute below the trigger.
        for j in range(i+1,i+15):
            if raw[a,j,5]>0 and raw[a,j,3]<=threshold:
                out.append((j,a))
                break
    return out


def paired(daily,reference,variant):
    monthly = {}
    for d,s,h,k,_,_,pnl in daily:
        if k=="base" and s in (reference,variant):
            month = d[:7]
            monthly[month] = monthly.get(month,0.)+pnl*(1 if s==variant else -1)
    values = np.array(list(monthly.values()))
    rng = np.random.default_rng(26)
    sample = rng.choice(values,(5000,len(values)),replace=True).sum(1)
    return [reference,variant,len(values),values.sum(),*np.quantile(sample,[.025,.975])]


def run(folder):
    lower_priority()
    manifest = json.loads((folder/"manifest.json").read_text())
    if manifest["info"]["code"]!=fingerprint():
        raise ValueError("Rebuild grid")
    with np.load(folder/"predictions.npz",allow_pickle=False) as data:
        plan = rank(data["keys"],data["mean"])
        expected = np.unique(data["keys"][:,0])
    bad = set(manifest["info"]["bad"])
    days,daily,ledger,state = [],[],[],{}
    with ProcessPoolExecutor(2,initializer=lower_priority) as pool:
        tasks = [(m,bad) for m in months("2024-01","2027-01")]
        for start,panel,sessions in pool.map(prepare_month,tasks):
            m = utc(start)[:7]
            path = ROOT/(m+".npz")
            if sha256(path.read_bytes()).hexdigest()!=manifest["info"]["files"][m]:
                raise ValueError("Grid data changed")
            with np.load(path,allow_pickle=False) as source:
                if sha256(panel.tobytes()).hexdigest()!=source["source"].item():
                    raise ValueError("Price data changed")
            for d,events in sessions:
                days.append(d)
                raw = panel[:,(d-start)//DAY]
                date = utc(d)[:10]
                candidates = plan.get(d,[])
                rules = (("original",simulate,events["original"]),("extended",swing,events["original"]),
                         ("average",swing,candidates),("wait",swing,retracement(raw,candidates)))
                for name,func,triggers in rules:
                    for mode,rule in FRICTION.items():
                        key = (name,"hour" if func is simulate else "swing",mode)
                        cash,ready = state.get(key,(CAPITAL,d))
                        orders,balance,until = func(raw,triggers,rule,cash,(ready-d)//MINUTE)
                        state[key] = balance,d+until*MINUTE
                        ledger.extend([[date,*key,*o] for o in orders])
                        daily.append([date,*key,len(triggers),len(orders),balance-cash])
    np.testing.assert_array_equal(days,expected)
    with (folder/"days.csv").open() as f:
        check = [float(r["net"]) for r in csv.DictReader(f) if r["setup"]=="average"]
    np.testing.assert_allclose(check,[r[-1] for r in daily if r[1]=="average"],atol=1e-8)
    result = []
    for period,lo,hi in (("all","2024","2027"),("2024","2024","2025"),("2025","2025","2026"),
                         ("2026","2026","2027"),("recent","2026-11","2027")):
        result.extend([[period,*r] for r in stats([x for x in daily if lo<=x[0]<hi],
                                                 [x for x in ledger if lo<=x[0]<hi])])
    save_csv(folder/"comparison.csv","period setup horizon costs days active_days trades wins gross net bps_by_cost without_best_day closed_dd_pct participation_over_1pct",result)
    save_csv(folder/"paired.csv","reference variant months net_difference low95 high95",
             [paired(daily,x,y) for x,y in (("original","average"),("extended","average"),("average","wait"))])
    save_csv(folder/"comparison-trades.csv","day setup horizon costs asset signal_min entry_min decision_min exit_min reason cost proceeds gross net participation",ledger)
    atomic(folder/"comparison.json",json.dumps(dict(source=sha256(Path(__file__).read_bytes()).hexdigest(),
           predictions=sha256((folder/"predictions.npz").read_bytes()).hexdigest(),days=len(days)),indent=2))
    print(folder,len(days),"days verified",flush=True)


if __name__=="__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    run(parser.parse_args().folder)
