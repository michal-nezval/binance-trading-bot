"""Reconcile submitted budgets, settlement windows and dependence on individual days."""
import csv
import json
from collections import defaultdict
import score144 as z
from score144 import e,b,ROOT,m,LOAD,WINDOWS


def rows(name):
    with (ROOT/name).open(newline="") as src:
        for r in csv.DictReader(src):
            yield (r["window"],r["scenario"],r["arm"],r["tag"]),r


def run():
    report=LOAD(ROOT/"result.json")
    m.check(report["code"]==z.version() and all(m.digest(ROOT/k)==v for k,v in report["files"].items()),
            "Changed scores")
    returns=defaultdict(dict)
    for k,r in rows("daily.csv"):
        m.check(r["day"] not in returns[k],"Duplicate day")
        returns[k][r["day"]]=float(r["net"])
    orders=defaultdict(list)
    for k,r in rows("orders.csv"):
        orders[k,r["day"]].append(r)
    count=0
    repeats=[]
    for k,daily in returns.items():
        w,sc,arm,tag=k
        m.check(tuple(daily)==tuple(WINDOWS[w]),"Wrong calendar")
        stats=report["groups"][w][sc]["arms"][arm][tag]
        cash=e.q.INITIAL
        total=repeat_days=nrepeat=nfilled=0
        for day,pnl in daily.items():
            n=0
            before=cash
            last=-1
            for r in orders.pop((k,day),[]):
                t=int(r["minute"])
                m.check(t*e.MIN>last,"Overlapping trade")
                e.match(float(r["cap"]),min(500,cash/20))
                net=float(r["net"])
                if int(r["filled"]):
                    last=int(r["last_us"])
                    if last<0:
                        m.check(stats["halt"]=="inventory "+day,"Unexplained open inventory")
                        last=1440*e.MIN
                    m.check(last>t*e.MIN,"Early sale")
                    if n:
                        total+=net
                        nrepeat+=1
                        repeat_days+=int(n==1)
                    if w=="combined" and tag=="standard":
                        repeats.append((sc,arm,day,n+1,t,r["asset"],net,r["reason"],last))
                    n+=1
                    cash+=net
                else:
                    last=(t+e.RULES[sc].sale+1)*e.MIN-1
                    e.match(net,0.)
            nfilled+=n
            e.match(cash-before,pnl)
        m.check((nfilled,nrepeat,repeat_days)==(stats["filled"],stats["repeats"],stats["repeat_days"]),
                "Changed count")
        e.match(total,stats["repeat_pnl"])
        e.match(cash-e.q.INITIAL,stats["net"])
        count+=nfilled
    m.check(not orders and len(returns)==336 and count==report["checked"],"Missing simulation")
    effects={}
    for arm in b.ARMS:
        rule,policy=arm.rsplit("_",1)
        if rule.endswith("first"):
            continue
        def values(label):
            return returns["combined","normal",label,"standard"]
        full,ref=values(arm),values(rule.split("_")[0]+"_first_"+policy)
        delta={d:v-ref[d] for d,v in full.items()}
        high=max(delta,key=delta.get)
        low=min(delta,key=delta.get)
        effects[arm]=dict(increment=sum(delta.values()),best=high,best_difference=delta[high],worst=low,
                          worst_difference=delta[low],without_best_difference=sum(delta.values())-delta[high],
                          october10=full[e.r.OUTLIER],october10_difference=delta[e.r.OUTLIER])
    path=ROOT/"sequence.csv"
    m.save_csv(path,"scenario arm day number minute asset net reason last_us",repeats)
    result=dict(source=m.digest(ROOT/"result.json"),code=m.digest(m.BASE/"audit144.py"),file=m.digest(path),
                accounts=len(returns),checked=count,effects=effects)
    m.atomic(ROOT/"audit.json",json.dumps(result,indent=2,allow_nan=False))
    for k in ("fast_fresh_learned","fast_all_learned","fast_all_ten","both_once_learned"):
        print(k,effects[k])


if __name__=="__main__":
    run()
