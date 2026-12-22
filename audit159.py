"""Audit exported paths and decompose the screen's allocation effect by rank."""
import csv
from collections import defaultdict
import json
import score159 as s
from score159 import m,e,ROOT,LOAD,a


def grouped(name):
    result=defaultdict(lambda:defaultdict(list))
    with (ROOT/name).open(newline="",encoding="utf-8-sig") as file:
        for r in csv.DictReader(file):
            result[r["window"],r["cost"],r["arm"],r["tag"]][r["day"]].append(r)
    return result


def compare(single,adaptive):
    m.check(set(single)==set(adaptive),"Account halt changed sample")
    extra=main=0.
    deltas={}
    for d,rows in adaptive.items():
        m.check(rows[0]["asset"]==single[d][0]["asset"] and len(single[d])==1,"Wrong asset")
        first=float(rows[0]["net"])-float(single[d][0]["net"])
        rest=sum(float(r["net"]) for r in rows[1:])
        if len(rows)>1:
            deltas[d]=first+rest
        extra+=rest
        main+=first
    return dict(split=len(deltas),improved=sum(v>1e-8 for v in deltas.values()),additional=extra,
                change_first=main,delta=main+extra,dates=deltas)


def equal_weight(days,daily,w,sc):
    def path(policy):
        src=daily[w,sc,"regime_"+policy,"standard"]
        return [float(src[d][0]["net"]) for d in days]
    four,one=path("four"),path("one")
    delta=[x-y for x,y in zip(four,one,strict=True)]
    return dict(better=sum(x>1e-8 for x in delta),worse=sum(x< -1e-8 for x in delta),
                bounds=e.r.perf.bootstrap(four,one))


def run():
    info=LOAD(ROOT/"result.json")
    m.check(info["code"]==s.version() and all(m.digest(ROOT/k)==v for k,v in info["files"].items()),"Drift")
    events=LOAD(ROOT/"events.json")
    m.check(events==a.prepare(LOAD(a.data.s.OUT/"selection.json"),a.prev.s.read()),"Changed capacity")
    daily=grouped("daily.csv")
    orders=grouped("orders.csv")
    effects={}
    count=fills=0
    for w,days in s.WINDOWS.items():
        effects[w]={}
        for sc in e.RULES:
            res=info["groups"][w][sc]
            effect=effects[w][sc]=compare(orders[w,sc,"regime_one","standard"],
                                          orders[w,sc,s.PRIMARY,"standard"])
            effect["equal_four"]=equal_weight(days,daily,w,sc)
            e.match(effect["delta"],res[s.PRIMARY]["standard"]["net"]-res["regime_one"]["standard"]["net"])
            for arm in s.ARMS:
                for tag,stats in res[arm].items():
                    key=w,sc,arm,tag
                    changes=daily.pop(key)
                    records=orders.pop(key)
                    m.check(list(changes)==list(days) and set(records)<=set(days),"Missing day")
                    cash=10000.
                    paid=0.
                    n=0
                    path={}
                    for d,updates in changes.items():
                        m.check(len(updates)==1,"Multiple points")
                        ev=events.get(d)
                        expected=bool(ev and (arm.startswith("all_") or ev["take"]) and d not in stats["omitted"]
                                      and (not stats["halt"] or d<=stats["halt"].split()[-1]))
                        rows=records.get(d,[])
                        m.check(expected==bool(rows),"Unexpected day")
                        if rows:
                            budget=min(2000.,cash*.2)
                            caps=a.allocate(arm.split("_")[1],budget,ev["estimate"])
                            for i,(r,cap) in enumerate(zip(rows,caps,strict=True)):
                                m.check(int(r["rank"])==i+1 and r["asset"]==ev["rank"][i] and
                                        int(r["minute"])==ev["minute"],"Wrong order")
                                e.match(cap,float(r["cap"]))
                                filled=int(r["filled"])
                                spend=float(r["paid"])
                                m.check(0<=spend<=cap+1e-7 and filled==(spend>0),"Wrong fill")
                                n+=filled
                                paid+=spend
                        v=sum(float(r["net"]) for r in rows)
                        path[d]=float(updates[0]["net"])
                        e.match(v,path[d])
                        cash+=v
                    if tag=="standard":
                        omitted=sorted(path,key=path.get,reverse=True)[:3]
                        m.check(not stats["omitted"],"Excluded control")
                    elif tag=="ex3":
                        m.check(stats["omitted"]==omitted,"Wrong exclusion")
                    else:
                        m.check(stats["omitted"]==[e.r.OUTLIER],"Wrong stress")
                    e.match(cash-10000,stats["net"])
                    e.match(paid,stats["paid"])
                    m.check(n==stats["filled"],"Fill mismatch")
                    count+=1
                    fills+=n
    m.check(not orders and not daily and fills==info["checked"] and count==192,"Coverage mismatch")
    audit=dict(accounts=count,fills=fills,effects=effects,source=m.digest(ROOT/"result.json"),audit=m.digest(m.BASE/"audit159.py"))
    m.atomic(ROOT/"audit.json",json.dumps(audit,indent=2))
    print(count,fills)
    for w,costs in effects.items():
        for sc in ("normal","combined_stress"):
            print(w,sc,{k:round(v,3) for k,v in costs[sc].items() if k not in ("dates","equal_four")})


if __name__=="__main__":
    run()
