"""Independent coefficient fits, clock checks, historical packed outcomes and account sums."""
import csv
import json
from collections import defaultdict
import numpy as np
import score129 as s
from score129 import ROOT,c,a,m,o,DAYS,ARMS,STEP,WINDOWS,SCENARIOS


def coefficients():
    signals,weights=s.read()
    panel=c.bars.bars().reshape(len(m.DAYS),288,8,3)
    count=0
    for i,day in enumerate(DAYS,28):
        past=panel[i-28:i,:286:3]
        delta=np.diff(np.log(past[...,1]),axis=1).reshape(-1,8)
        valid=past[...,2]>0
        both=(valid[:,:-1]&valid[:,1:]).reshape(-1,8)
        betas=[]
        for k,asset in enumerate(m.ASSETS[2:],2):
            use=both[:,[0,1,k]].all(1)
            slope=np.linalg.lstsq(delta[use,:2].mean(1,keepdims=True),delta[use,k],rcond=None)[0][0]
            m.check(abs(slope-weights[day,asset])<1e-10,"Bad coefficient")
            betas.append(slope)
        observed={int(row["minute"]):row for row in signals.get(day,[])}
        price=panel[i,:, :,1]
        volume=panel[i,:, :,2]
        for j in range(3,267):
            if (volume[[j-3,j]]<=0).any() or (price[j,:2]/price[j-3,:2]<1.01).any():
                continue
            move=np.log(price[j]/price[j-3])
            gap=np.array(betas)*move[:2].mean()-move[2:]
            if gap.max()<2*c.COST:
                continue
            row=observed.pop((j+1)*STEP)
            roles=(m.ASSETS[2+gap.argmax()],m.ASSETS[2+gap.argmin()],m.ASSETS[2+move[2:].argmin()],"BTC","ETH")
            m.check(roles==tuple(row[k] for k in ARMS),"Wrong ranking")
            count+=1
        m.check(not observed,"Extra events")
    return count


def outcome_check():
    a.ready94.labels()
    with (o.OUT/"ledger.csv").open(newline="") as src:
        ledger={(r["day"],r["asset"]):r for r in csv.DictReader(src)}
    alternatives=defaultdict(list)
    with (ROOT/"alternatives.csv").open(newline="") as src:
        for row in csv.DictReader(src):
            alternatives[row["day"],row["asset"]].append(row)
    events=defaultdict(dict)
    sc=SCENARIOS.index("normal")
    for key,rows in alternatives.items():
        data=o.read(*key,ledger[key])
        for row in rows:
            slot=int(row["minute"])//STEP
            where=o.position(slot,slot+12)
            done=data["finish"][sc,where]
            filled=done!=o.MISSING
            net=data["net"][sc,where] if filled else 0.
            m.check(filled==(row["filled"]=="True") and abs(net-float(row["net"]))<1e-7 and
                    done!=o.RESIDUAL and int(done)==int(row["last"]),"Different 60-minute execution")
            events[row["day"],row["minute"]][row["asset"]]=net
    with (ROOT/"events.csv").open(newline="") as src:
        for row in csv.DictReader(src):
            values=events.pop((row["day"],row["minute"]))
            mean=np.mean([values[k] for k in m.ASSETS[2:] if k!=row["asset"]])
            m.check(len(values)==8 and abs(mean-float(row["other"]))<1e-8 and
                    abs(values[row["asset"]]-float(row["net"]))<1e-8,"Bad price comparison")
    m.check(not events,"Unused outcomes")
    return sum(len(rows) for rows in alternatives.values())


def accounts(info):
    daily=defaultdict(dict)
    orders=defaultdict(list)
    for name,groups in (("orders",orders),("daily",daily)):
        with (ROOT/(name+".csv")).open(newline="") as src:
            for row in csv.DictReader(src):
                group=groups[row["window"],row["scenario"],row["arm"],row["sample"]]
                if name=="orders":
                    group.append(row)
                else:
                    m.check(row["day"] not in group,"Repeated day")
                    group[row["day"]]=float(row["net"])
    count=0
    for window,sl in WINDOWS.items():
        for sc in SCENARIOS:
            for arm in ARMS:
                ref=info["periods"][window]["scenarios"][sc]["arms"][arm]
                for tag in ("all","ex3"):
                    key=window,sc,arm,tag
                    net=dict.fromkeys(DAYS[sl],0.)
                    tx=orders.pop(key,[])
                    for t in tx:
                        m.check(tag=="all" or t["day"] not in ref["omitted"],"Excluded trade")
                        net[t["day"]]+=float(t["net"])
                    days=daily.pop(key)
                    m.check(list(net)==list(days) and len(tx)==ref[tag]["submitted"] and
                            abs(sum(net.values())-ref[tag]["net"])<1e-7,"Ledger mismatch")
                    np.testing.assert_allclose(list(net.values()),list(days.values()),atol=1e-8,rtol=0.)
                    count+=1
    m.check(not daily and not orders,"Unknown model")
    return count


def run():
    info=a.ready94.load(ROOT/"result.json")
    m.check(info["code"]==s.version() and all(m.digest(ROOT/k)==h for k,h in info["files"].items()),
            "Changed scores")
    stats=dict(events=coefficients(),alternatives=outcome_check(),accounts=accounts(info),
               source=m.digest(ROOT/"result.json"),code=m.digest(m.BASE/"audit129.py"))
    m.check(stats["events"]*8==stats["alternatives"],"Lost cases")
    m.atomic(ROOT/"audit.json",json.dumps(stats,indent=2))
    print(stats)


if __name__=="__main__":
    m.lower_priority()
    run()
