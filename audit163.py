"""Cross-check clocks, sizes and balances and separate all opportunities from account returns."""
from collections import defaultdict
import json
import score163 as q
from score163 import s,m,e,ROOT,WINDOWS,ARMS


def read(name,keys):
    result=defaultdict(lambda:defaultdict(list))
    for row in s.a.read("leaders163/"+name):
        key=tuple(row[k] for k in keys.split())
        result[key][row["day"]].append(row)
    return result


def opportunity(rows,picks,arm,days):
    values=[]
    for d in days:
        if d not in picks:
            continue
        txs=rows[d]
        names=picks[d] if arm=="leaders" else ["BTC"]
        m.check([r["asset"] for r in txs]==names and
                all(float(r["cap"])==2000/len(names) for r in txs),"Wrong fixed exposure")
        values.append(sum(float(r["net"]) for r in txs))
    return dict(days=len(values),net=sum(values),positive=sum(v>0 for v in values),
                ex3=sum(sorted(values,reverse=True)[3:]))


def run():
    data=s.LOAD(ROOT/"result.json")
    m.check(data["code"]==q.version() and all(m.digest(ROOT/k)==v for k,v in data["files"].items()),"Drift")
    info=s.LOAD(ROOT/"signals.json")
    picks=info["signals"]
    keys="window cost arm tag"
    daily=read("daily.csv",keys)
    orders=read("orders.csv",keys)
    fixed=read("fixed.csv","cost arm")
    summary={}
    count=fills=0
    for w,days in WINDOWS.items():
        for sc in e.RULES:
            for arm in ARMS:
                by_day=fixed[sc,arm]
                m.check(set(by_day)==set(picks),"Lost dates")
                summary[w+"/"+sc+"/"+arm]=opportunity(by_day,picks,arm,days)
                for tag,stats in data["groups"][w][sc][arm].items():
                    key=w,sc,arm,tag
                    path=daily.pop(key)
                    txs=orders.pop(key)
                    m.check(list(path)==list(days) and set(txs)<=set(days),"Coverage")
                    if tag=="standard":
                        best=sorted(days,key=lambda d:float(path[d][0]["net"]),reverse=True)[:3]
                        m.check(not stats["omitted"],"Unexpected omissions")
                    else:
                        m.check(best==stats["omitted"],"Wrong exclusion")
                    cash=10000.
                    n=0
                    paid=0.
                    for d,entry in path.items():
                        active=(d in picks and d not in stats["omitted"] and
                                (not stats["halt"] or d<=stats["halt"].split()[-1]))
                        rows=txs.get(d,[])
                        names=(picks[d] if arm=="leaders" else ["BTC"]) if active else []
                        m.check(len(entry)==1 and [r["asset"] for r in rows]==names,"Wrong orders")
                        for row in rows:
                            e.match(float(row["cap"]),min(2000,cash*.2)/len(names))
                            value=float(row["paid"])
                            paid+=value
                            m.check(0<=value<=float(row["cap"]) and (value>0)==int(row["filled"]),"Invalid fill")
                            if value:
                                m.check(15<int(row["trigger"])<=1395 and
                                        int(row["trigger"])<int(row["last"])<1440,"Invalid clock")
                                n+=1
                        net=sum(float(r["net"]) for r in rows)
                        e.match(net,float(entry[0]["net"]))
                        cash+=net
                    e.match(stats["net"],cash-10000)
                    e.match(stats["paid"],paid)
                    m.check(n==stats["filled"],"Fill mismatch")
                    count+=1
                    fills+=n
    m.check(not orders and not daily and count==48,"Account mismatch")
    audit=dict(accounts=count,fills=fills,source=m.digest(ROOT/"result.json"),audit=m.digest(m.BASE/"audit163.py"),
               opportunities=summary)
    m.atomic(ROOT/"audit.json",json.dumps(audit,indent=2))
    print(count,fills)
    for k,v in summary.items():
        if "/normal/" in k or "/combined_stress/" in k:
            print(k,v)


if __name__=="__main__":
    run()
