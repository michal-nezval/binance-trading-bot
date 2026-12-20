"""Verify the entry gate against the reference replay and audit its concentration."""
import csv
import json
import math
from collections import defaultdict
import numpy as np

from exit38 import OUT, PLAN, DAY, adjust31, audit33, filter_buys, save_csv, utc
from periodic27 import edge, stamp, STEP, replay, costs, CAPITAL, LIMIT, STOP


def read(name):
    with (OUT/name).open() as f:
        return list(csv.DictReader(f))


def monthly(t,p,scales,training,orders):
    output = []
    starts = list(scales)
    for s,e in zip(starts,starts[1:]+[audit33.END]):
        mask = (t>=s)&(t<e)
        signals = p[mask].max(1)
        scale = scales[s]
        n = len([r for r in orders if s<=int(r["start_ms"])<e])
        fit = training[s]
        reason = "active"
        if int(fit["unresolved"]):
            reason = "unresolved"
        elif int(fit["days"])<PLAN["min_days"]:
            reason = "sample"
        elif not scale:
            reason = "nonpositive"
        elif signals.max()*scale<=edge():
            reason = "cost"
        if n and reason!="active":
            raise ValueError("Unexpected entry")
        output.append([utc(s)[:7],fit["days"],scale,signals.max()*scale,
                       int(sum(signals>edge())),int(sum(signals*scale>edge())),n,reason])
    return output


def main():
    training = {stamp(r["month"]+"-01"):r for r in read("fit.csv")}
    scales = {s:float(r["scale"]) for s,r in training.items()}
    entries = read("exits.csv")
    summary = read("simulation.csv")
    rows,months = [],[]
    for quote in ("USDC","USDT"):
        with np.load(audit33.OUT/f"{quote}.npz",allow_pickle=False) as data:
            t,p,m,f = (data[k] for k in ("t","scores","marks","fills"))
        for scenario,(delay,slip) in adjust31.PLAN["scenarios"].items():
            def select(r):
                return r["quote"]==quote and r["scenario"]==scenario
            orders = list(filter(select,entries))
            base, = filter(select,summary)
            revised,ok = filter_buys(t,p,f,scales,slip)
            _,tx,curve,held,*_ = replay(t,p,m,revised,delay=delay,slip=slip)
            if held is not None or not math.isclose(curve[-1]-CAPITAL,float(base["net"]),abs_tol=1e-8):
                raise ValueError("Failed to reproduce closed result")
            daily = defaultdict(float)
            overnight = 0
            for trade,r in zip(tx,orders,strict=True):
                s,e,a,reason,_,px,exit_px,cost,net,_ = trade
                if (s,e,a,reason)!=(int(r["start_ms"]),int(r["end_ms"]),r["asset"],r["reason"]):
                    raise ValueError("Different execution")
                if not math.isclose(net,float(r["net"]),abs_tol=1e-8):
                    raise ValueError("Net mismatch")
                daily[s//DAY]+=net
                overnight += int(s//DAY!=e//DAY)
            top = sorted(daily,key=daily.get,reverse=True)[:3]
            if base["removed"]!=" ".join(utc(d*DAY)[:10] for d in top):
                raise ValueError("Wrong three days")
            retained = math.fsum(v for d,v in daily.items() if d not in top)
            _,changed,other,left,*_ = replay(t,p,m,adjust31.exclude(t,revised,top),delay=delay,slip=slip)
            if left is not None or not math.isclose(other[-1]-CAPITAL,float(base["ex3"]),abs_tol=1e-8):
                raise ValueError("Exclusion mismatch")
            existing = {(a,b,c) for a,b,c,*_ in tx}
            new = [r for r in changed if tuple(r[:3]) not in existing]
            rows.append([quote,scenario,len(tx),overnight,utc(tx[0][0]),utc(tx[-1][1]),
                        sum(daily.values()),sum(daily[d] for d in top),retained,other[-1]-CAPITAL,
                        len(new),sum(r[8] for r in new)])
            if scenario=="normal":
                months.extend([[quote,*row] for row in monthly(t,p,scales,training,orders)])
    save_csv(OUT/"concentration.csv","quote scenario trades overnight first_entry last_sale net top_three fixed_rest replay_rest new_trades new_net",rows)
    save_csv(OUT/"months.csv","quote month training_days scale max_bp raw_above_cost corrected_above_cost entries status",months)
    print(rows[0],flush=True)


if __name__=="__main__":
    main()
