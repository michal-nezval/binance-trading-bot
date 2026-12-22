"""Verify the frozen chronology and independently balance each portfolio CSV."""
from collections import defaultdict,deque
import csv
import json
import math
import numpy as np

import replay95 as replay
from replay95 import a,m,o,tape,q


def equal(actual,expected):
    m.check(math.isclose(float(actual),float(expected),rel_tol=1e-10,abs_tol=1e-7),
            f"Accounting mismatch {actual} vs {expected}")


def verify_dates(row,fold,task,arm):
    m.check(row["task"]==task and row["arm"]==arm and row["start"]==fold.start and
            a.DAYS[fold.fit.start]<=row["fit_last"]<=a.DAYS[fold.fit.stop-1] and
            a.DAYS[fold.calibration.start]<=row["calibration_first"]<=row["calibration_last"]
            <=a.DAYS[fold.calibration.stop-1] and row["fit"]>0 and row["calibration"]["support"]>0,
            "Invalid training interval")


def chronology():
    ready=a.verified()
    n=0
    for task in ("sell","buy"):
        for fold in a.folds(task):
            for arm in a.ARMS:
                root=a.OUT/"models"/fold.start
                title=f"{task}-{arm}"
                row=a.ready94.load(root/f"{title}.json")
                verify_dates(row,fold,task,arm)
                m.check(row["ready"]==ready and row["spec"]==m.digest(a.PLAN) and
                        set(row["models"])=={title+"-regression.txt",title+"-binary.txt"} and
                        all(m.digest(root/k)==v for k,v in row["models"].items()),"Unbound model")
                n+=len(row["models"])
    return n


def read(name,report):
    path=replay.OUT/(name+".csv")
    m.check(m.digest(path)==report["files"][path.name],"Changed ledger")
    rows=defaultdict(deque)
    with path.open(newline="") as src:
        for r in csv.DictReader(src):
            rows[r["arm"],r["scenario"],r["variant"]].append(r)
    return rows


def balance(report,scores):
    ledgers={k:read(k,report) for k in ("days","orders","trades","sales")}
    count=0
    for arm,scenario in replay.KEYS:
        expected,prob,prior=scores[arm]
        result=report["scenarios"][scenario]["arms"][arm]
        delay,_,slip=q.f.PLAN["scenarios"][scenario]
        fee=q.f.PLAN["fee"]
        for variant in ("standard","ex3","unhalted"):
            key=arm,scenario,variant
            days,orders,trades,sales=(rows.pop(key,deque()) for rows in ledgers.values())
            m.check([r["day"] for r in days]==list(tape.TEST),"Wrong account dates")
            account=result[variant]
            blocked=account["halt"].split()[-1] if account["halt"] else None
            excluded=set(result["excluded"]) if variant=="ex3" else set()
            m.check(len(orders)==account["submitted"] and len(trades)==account["filled"],"Ledger size")
            cash=q.INITIAL
            gross=fees=slippage=0.
            by_day={}
            for d,entry in enumerate(days):
                day=entry["day"]
                start=cash
                last=-1
                if day not in excluded and (blocked is None or day<=blocked):
                    for t in np.flatnonzero(expected[d].max(1)>0):
                        minute=int(t)*q.f.STEP
                        if minute<=last:
                            continue
                        if not orders or orders[0]["day"]!=day:
                            m.check(blocked==day,"Skipped buy signal")
                            break
                        k=int(np.argmax(expected[d,t]))
                        identity=day,str(minute),m.ASSETS[k]
                        order=orders.popleft()
                        m.check(tuple(order[i] for i in ("day","minute","asset"))==identity,
                                "Wrong order or overlapping purchase")
                        equal(order["expected"],expected[d,t,k])
                        equal(order["probability"],prob[d,t,k])
                        equal(order["prior"],prior[d,t,k])
                        equal(order["budget"],min(q.f.TICKET,cash*q.f.PLAN["limit"]))
                        if order["filled"]=="False":
                            equal(order["net"],0)
                            continue
                        m.check(order["filled"]=="True" and len(trades)>0,"Missing trade")
                        trade=trades.popleft()
                        m.check(tuple(trade[i] for i in ("day","minute","asset"))==identity,
                                "Order does not match trade")
                        equal(trade["budget"],order["budget"])
                        first,trigger,sale,last=(int(trade[k]) for k in ("first","trigger","sale","last"))
                        m.check(first==minute+delay and first<trigger<=q.f.END and
                                trigger+delay==sale<=last<1440,"Wrong timing")
                        spent=float(trade["qty"])*float(trade["price"])
                        received=spent+float(trade["gross"])
                        equal(trade["paid"],spent*(1+fee)*(1+slip))
                        m.check(0<float(trade["paid"])<=float(order["budget"])+1e-8,"Over-budget purchase")
                        charge=fee*(spent*(1+slip)+received*(1-slip))
                        friction=slip*(spent+received)
                        equal(trade["fees"],charge)
                        equal(trade["slip"],friction)
                        net=received*(1-fee)*(1-slip)-float(trade["paid"])
                        equal(trade["net"],net)
                        equal(order["net"],net)
                        if float(trade["left"])>0:
                            m.check(last==1439 and account["halt"]=="inventory "+day,"Unreported inventory")
                        if variant=="standard":
                            for when in range(minute+q.f.STEP,trigger+int(trade["reason"]=="model"),q.f.STEP):
                                row=sales.popleft()
                                m.check(tuple(row[i] for i in ("day","minute","asset"))==identity and
                                        int(row["at"])==when and (float(row["score"])>0)==(when==trigger),
                                        "Seller decisions and exit disagree")
                        gross+=received-spent
                        fees+=charge
                        slippage+=friction
                        cash+=net
                        count+=1
                equal(entry["net"],cash-start)
                by_day[day]=float(entry["net"])
            if variant=="standard":
                m.check(sorted(by_day,key=by_day.get,reverse=True)[:3]==list(result["excluded"]),
                        "Wrong three dates removed")
            m.check(not orders and not trades and not sales,"Surplus orders")
            for name,value in (("net",cash-q.INITIAL),("gross",gross),("fees",fees),("slippage",slippage)):
                equal(account[name],value)
    m.check(not any(ledgers.values()),"Unexpected variant")
    return count


def run():
    report=a.ready94.load(replay.OUT/"result.json")
    m.check(a.ready94.load(replay.OUT/"status.json")["stage"]=="done" and
            report["training"]==replay.checked() and report["code"]==replay.version(),"Stale simulation")
    summary=dict(models=chronology(),trades=balance(report,replay.predictions()),
                 result=m.digest(replay.OUT/"result.json"),review=m.digest(m.BASE/"review95.py"))
    m.atomic(replay.OUT/"review.json",json.dumps(summary,indent=2))
    print(summary)


if __name__=="__main__":
    m.lower_priority()
    run()
