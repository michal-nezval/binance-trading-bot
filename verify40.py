"""Reconcile filled orders against the original minute ZIPs without using the simulator."""
import csv
import json
import math
from datetime import datetime
from collections import defaultdict
from pathlib import Path
import numpy as np
from intraday40 import PLAN, OUT, ASSETS, DAY, TICKET, LAST, circle, tether, stamp, lower_priority
from walk40 import LEFT, RIGHT
from report import save_csv, atomic


def check(condition, message):
    if not condition:
        raise ValueError(message)


def compare(x,y):
    check(math.isclose(float(x),float(y),abs_tol=1e-8,rel_tol=1e-10),f"{x} != {y}")


def reconcile(row,raw,cash):
    decision,entry,last = (datetime.fromisoformat(row[k]) for k in ("decision","entry","last_attempt"))
    check(decision.date()==entry.date()==last.date(),"Overnight")
    offset = (decision.day-1)*1440
    data = raw[offset:offset+1440]
    delay,share,slip = PLAN["scenarios"][row["scenario"]]
    minute = decision.hour*60+decision.minute
    first = minute+delay
    compare(first,entry.hour*60+entry.minute)
    check(minute%15==0 and minute<15*LAST,"Invalid decision")
    price = data[first,5]/data[first,4]
    budget = min(TICKET,cash*PLAN["limit"])
    compare(row["budget"],budget)
    check(budget>=PLAN["minimum_submitted"] and price>0,"Invalid order")
    fee = PLAN["fee"]
    spent = min(share*data[first,7],budget/(1+slip)/(1+fee))
    quantity = spent/price
    paid = spent*(1+slip)*(1+fee)
    compare(row["qty"],quantity)
    compare(row["cost"],paid)
    closes = data[minute+14:LAST*15:15,3]
    risk = np.flatnonzero(closes<=price*(1-PLAN["stop"]))
    down = np.diff(closes)<0
    decline = np.flatnonzero(down[1:] & down[:-1])+2
    steps,_,reason = min([(len(closes),2,"close")]+
        [(int(k)+1,j,name) for j,(idx,name) in enumerate(((risk,"risk"),(decline,"decline"))) for k in idx[:1]])
    check(reason==row["reason"],"Wrong trigger")
    sale = first+steps*15
    book = data[sale:]
    px = np.divide(book[:,5],book[:,4],out=book[:,0].copy(),where=book[:,4]>0)
    capacity = share*(book[:,5]-book[:,7])/px
    check(np.all(capacity>=0),"Negative volume")
    filled = np.minimum(quantity,capacity.cumsum())
    end = int(np.searchsorted(filled,quantity*(1-1e-12)))
    check(end<len(filled) and float(row["residual"])==0,"Unfinished sale")
    compare(sale+end,last.hour*60+last.minute)
    proceeds = float(np.diff(np.r_[0.,filled[:end+1]])@px[:end+1])
    compare(row["proceeds_before_costs"],proceeds)
    fees = fee*(spent*(1+slip)+proceeds*(1-slip))
    slippage = slip*(spent+proceeds)
    gross = proceeds-spent
    net = gross-slippage-fees
    compare(row["net"],net)
    return sale,[paid,gross,fees,slippage,net,float(row["forecast_bp"])*TICKET/10000,
            int(paid<budget-1e-8),int(paid<10),int(end>0)]


def read(name,out=OUT):
    with (out/name).open(encoding="utf-8-sig",newline="") as file:
        return list(csv.DictReader(file))


def main(out=OUT):
    lower_priority()
    accounts = read("simulation.csv",out)
    orders = read("trades.csv",out)
    by_market = defaultdict(list)
    previous,cash,totals = {},{},defaultdict(list)
    with np.load(out/"scores.npz",allow_pickle=False) as signals:
        scores = {q:signals[q] for q in ("USDT","USDC")}
        np.testing.assert_array_equal(signals["t"],np.arange(LEFT,RIGHT,DAY))
    for row in orders:
        quote,scenario = row["quote"],row["scenario"]
        key = quote,scenario
        when = row["decision"]
        check(previous.get(key,"")<when,"Concurrent positions")
        previous[key] = row["last_attempt"]
        day = (stamp(when[:10])-LEFT)//DAY
        idx = int(when[11:13])*4+int(when[14:])//15
        check(0<=day<(RIGHT-LEFT)//DAY,"Date out of range")
        pred = scores[quote][day,idx]
        check(pred.max()>0 and ASSETS[pred.argmax()]==row["asset"],"Wrong selection")
        compare(row["forecast_bp"],pred.max())
        before = cash.get(key,PLAN["initial_cash"])
        by_market[quote,when[:7],row["asset"]].append((row,before))
        cash[key] = before+float(row["net"])
    for (q,month,asset),group in sorted(by_market.items()):
        raw = (circle if q=="USDC" else tether)(asset,month)
        for r,before in group:
            _,values = reconcile(r,raw,before)
            for name in ("all",r["decision"][:4],r["reason"]):
                totals[q,r["scenario"],name].append(values)
    expected = {(q,s) for q in ("USDT","USDC") for s in PLAN["scenarios"]}
    check(len(accounts)==len(expected) and set(cash)<=expected and
          {(r["quote"],r["scenario"]) for r in accounts}==expected,"Scenario missing")
    for r in accounts:
        key = r["quote"],r["scenario"]
        values = totals[key+("all",)]
        compare(len(values),r["trades"])
        compare(cash.get(key,PLAN["initial_cash"])-PLAN["initial_cash"],r["net"])
        compare(sum(v[6] for v in values),r["partial"])
    results = [[*key,len(v),*(math.fsum(col) for col in zip(*v))] for key,v in sorted(totals.items())]
    save_csv(out/"costs.csv","quote scenario group trades paid gross fees slippage net predicted partial below10 multi_sell",results)
    audit = dict(confirmed=len(orders),archives=len(by_market),scenarios=len(accounts))
    atomic(out/"audit.json",json.dumps(audit,indent=2))
    print(audit)


if __name__=="__main__":
    main()
