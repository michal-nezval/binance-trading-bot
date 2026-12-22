"""Cross-check every reported trade clock with historical study 108 and aggregate by UTC day."""
import csv
import json
import math
from score148 import ROOT,m,version,prior,e


def read(path):
    with path.open(newline="",encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def run():
    data=prior.LOAD(ROOT/"result.json")
    file=ROOT/"trades.csv"
    m.check(data["code"]==version() and m.digest(file)==data["trades"],"Changed result")
    source=m.BASE/"reports/timing108"
    proof=prior.LOAD(source/"result.json")
    m.check(m.digest(source/"clocks.csv")==proof["files"]["clocks"],"Changed 108 tape")
    old=read(source/"clocks.csv")
    windows=dict(standard=(60,120,60),early=(15,60,60),later=(30,60,60),equal=(60,105,60),
                 sale=(60,120,15),both=(15,60,15))
    events={r["day"]:(int(r["minute"]),r["asset"]) for r in old if r["arm"]=="early"}
    m.check(len(events)==55,"Signal coverage")
    rows=read(file)
    series={}
    for row in rows:
        day=row["day"]
        t,k=events[day]
        m.check(int(row["minute"])==t and row["asset"]==k,"Changed selection")
        start,end,lag=windows[row["clock"]]
        b0,b1,s0,s1=[int(row[x]) for x in ("buy_first","buy_last","sell_first","sell_last")]
        trigger=int(row["trigger"])
        m.check((t*60+start)*10**6<=b0<=b1<(t*60+end)*10**6<=trigger*60000000 and
                (trigger*60+lag)*10**6<=s0<=s1<86400000000,"Clock error")
        run=series.setdefault((row["cost"],row["arm"],row["clock"]),{})
        m.check(day not in run,"Duplicated signal")
        run[day]=row
    for sc,items in data["groups"]["combined"].items():
        for label,group in items.items():
            for clock,stats in group["arms"].items():
                trades=series[sc,label,clock]
                target=stats["full"]
                m.check(len(trades)==target["filled"] and
                        sum(t["reason"]=="risk" for t in trades.values())==target["stops"],"Count error")
                for col in ("paid","net"):
                    e.match(math.fsum(float(t[col]) for t in trades.values()),target[col])
                if clock in ("early","standard"):
                    ref={r["day"]:int(r["buy_first_us"]) for r in old
                         if r["arm"]==("normal" if clock=="standard" else "early")}
                    m.check({day:int(t["buy_first"]) for day,t in trades.items()}==ref,"First print mismatch")
    m.check(len(series)==36,"Unexpected variant")
    def net(clock,day):
        return float(series["normal","model",clock].get(day,{}).get("net",0))
    changes={k:net("early",k)-net("standard",k) for k in events}
    e.match(math.fsum(changes.values()),data["groups"]["combined"]["normal"]["model"]["vs"]["standard"]["net"])
    results=dict(source=m.digest(ROOT/"result.json"),code=m.digest(m.BASE/"audit148.py"),
                 rows=len(rows),groups=len(series),improved=sum(v>0 for v in changes.values()),
                 changes=dict(sorted(changes.items(),key=lambda item:item[1])))
    m.atomic(ROOT/"audit.json",json.dumps(results,indent=2))
    print(len(rows),results["improved"],list(results["changes"].items())[:2])


if __name__=="__main__":
    run()
