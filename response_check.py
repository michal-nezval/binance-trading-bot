"""Compare the selected asset with buying BTC or the weakest asset at the same instant."""
import csv
import math
from collections import defaultdict

from btc_response import OUT,NAMES
from exits import MARKETS
from market import utc
from report import save_csv
from spot_archive import DAY


def read(name):
    with (OUT/name).open(encoding="utf-8") as file:
        return list(csv.DictReader(file))


def selected(signals,direction):
    if direction not in ("up","down","first"):
        raise ValueError("Invalid signal selector")
    chosen={}
    for r in sorted(signals,key=lambda r:int(r["t"])):
        if direction=="first" or r["direction"]==direction:
            chosen.setdefault(int(r["t"])//DAY,r)
    return list(chosen.values())


def validate():
    signals=read("signals.csv")
    log=defaultdict(dict)
    for r in read("matched.csv"):
        key=int(r["t"]),r["market"],int(r["hold"])
        if r["asset"] in log[key]:
            raise ValueError("Duplicate sale")
        log[key][r["asset"]]=r
    for signal in signals:
        t=int(signal["t"])
        if utc(t)!=signal["decision_utc"] or float(signal["gap"])<.006 or float(signal["z"])<2:
            raise ValueError("Invalid time or response")
        for market in MARKETS:
            for h in (30,210):
                group=log[t,market.label,h]
                if set(group)!=set(NAMES):
                    raise ValueError("Incomplete controls")
                for asset,r in group.items():
                    if (r["direction"]!=signal["direction"] or r["decision_utc"]!=utc(t)
                            or int(r["picked"])!=int(asset==signal["asset"])
                            or int(r["weakest"])!=int(asset==signal["weakest"])
                            or not 0<=float(r["paid"])<=125+1e-8 or not math.isfinite(float(r["net"]))):
                        raise ValueError("Inconsistent comparator")
    if len(log)!=len(signals)*len(MARKETS)*2:
        raise ValueError("Unmatched signals")
    return signals,log


def summarize(events,log,mode,h):
    profits,common,btc,weak=[],[],[],[]
    changed=0
    for s in events:
        g=log[int(s["t"]),mode,h]
        r=g[s["asset"]]
        if float(r["paid"])>0:
            profits.append(float(r["net"]))
        # Restrict the comparison to full budgets in all five markets.
        if all(math.isclose(float(v["paid"]),125.,abs_tol=1e-8) for v in g.values()):
            common.append(float(r["net"]))
            btc.append(float(g["BTC"]["net"]))
            weak.append(float(g[s["weakest"]]["net"]))
            changed+=s["weakest"]!=s["asset"]
    return [len(events),len(profits),sum(x>0 for x in profits),math.fsum(profits),
            math.fsum(sorted(profits)[:-3]),len(common),changed,
            math.fsum(common),math.fsum(btc),math.fsum(weak)]


def run():
    signals,log=validate()
    rows=[]
    for direction in ("up","down","first"):
        chosen=selected(signals,direction)
        for period,start,end in (("2021","2021","2022"),("full","2022","2027"),
                                 ("early","2022","2025"),("recent","2025","2027")):
            events=[s for s in chosen if start<=s["decision_utc"]<end]
            for market in MARKETS:
                for h in (30,210):
                    values=summarize(events,log,market.label,h)
                    rows.append([direction,period,market.label,h,*values])
                    if market.label=="normal" or period=="full" and h==210:
                        print(direction,period,market.label,h,*[round(x,2) for x in values])
    save_csv(OUT/"checks.csv","rule period market hold events buys wins net ex3 common changed "
             "common_net btc_net weakest_net",rows)


if __name__=="__main__":
    run()
