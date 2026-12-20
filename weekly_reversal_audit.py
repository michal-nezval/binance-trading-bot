"""Verify the executed schedule and attribute changes to separate trading decisions."""
import csv
import math
from collections import defaultdict
from datetime import datetime

from engine import CAPITAL
from exit_sensitivity import resample,sensitivity
from regime_test import START,END
from report import save_csv
from spot_archive import months
from weekly_reversals import OUT,LEVELS


def read(name,root=OUT):
    with (root/(name+".csv")).open(encoding="utf-8") as file:
        yield from csv.DictReader(file)


def index(r):
    return r["period"],r["market"],r["rule"]


def group(key):
    for level in LEVELS:
        if key==level or key.startswith(level+"_"):
            return level
    raise ValueError("Invalid reversal rule")


def verify(summary,rows,signals,independent=False):
    period,market,rule=index(summary)
    cash=CAPITAL
    midnight=set()
    components=defaultdict(list)
    last=None
    primary=set()
    grouped=defaultdict(list)
    for r in rows:
        if float(r["unsold"]) or not r["day"]==r["entry"][:10]==r["sale"][:10]:
            raise ValueError("Invalid settlement")
        kind="primary" if r["extra"]=="0" else "midnight" if r["entry"][11:]=="00:16" else "impulse"
        grouped[r["day"],r["entry"],kind].append(r)
    daily=defaultdict(lambda:1.)
    for (date,entry,kind),batch in sorted(grouped.items()):
        day=datetime.fromisoformat(date).toordinal()
        paid=math.fsum(float(r["paid"]) for r in batch)
        pnl=math.fsum(float(r["pnl"]) for r in batch)
        if kind=="primary":
            primary.update((entry,r["pair"]) for r in batch)
        else:
            if len(batch)!=1 or paid>cash*.0125+1e-7:
                raise ValueError("Supplemental allocation exceeded")
            if kind=="midnight":
                if last is not None and day-last<6:
                    raise ValueError("Premature midnight entry")
                if paid:
                    midnight.add(date)
            else:
                if last is None or not (3 if rule.endswith("_late") else 1)<=day-last<6:
                    raise ValueError("Invalid impulse date")
                s=signals["2021" if period=="2021" else "full",group(rule),date]
                wait=datetime.fromisoformat(entry)-datetime.fromisoformat(s["decision_utc"])
                if (wait.total_seconds()!=960 or batch[0]["pair"]!=s["asset"]+"USDT"
                        or rule.endswith("_confirm") and not int(s["confirmed"])):
                    raise ValueError("Invalid impulse execution")
        if paid:
            components[kind].append((date,pnl/cash,pnl))
            daily[date]*=1+pnl/cash
            if not independent or kind!="impulse":
                last=day
        cash+=pnl
    if not math.isclose(cash/CAPITAL-1,float(summary["net"]),abs_tol=1e-8):
        raise ValueError("Different account ending balance")
    for name,key in (("primary","primary"),("midnight","midnight"),("impulse","impulses")):
        values=components[name]
        net=math.prod(1+x for _,x,_ in values)-1
        if (len(values)!=int(summary[key]) or sum(x>0 for _,x,_ in values)!=int(summary[name+"_wins"])
                or not math.isclose(net,float(summary[name+"_net"]),abs_tol=1e-8)):
            raise ValueError("Different "+name+" performance")
    return primary,midnight,{d:x-1 for d,x in daily.items()},components


def attribute(base,test):
    if base[0]!=test[0]:
        raise ValueError("Changed original primary orders")
    profit=[x[2] for x in test[3]["impulse"]]
    deltas=[]
    for name in ("primary","midnight","impulse"):
        deltas.append(math.fsum(p for _,_,p in test[3][name])-math.fsum(p for _,_,p in base[3][name]))
    return [len(base[1]-test[1]),len(test[1]-base[1]),*deltas,math.fsum(deltas),
            math.fsum(sorted(profit)[:-3]) if len(profit)>3 else None]


def run(independent=False):
    dest=OUT/"independent" if independent else OUT
    signals={(r["dataset"],r["filter"],r["decision_utc"][:10]):r for r in read("signals",dest)}
    ledger=defaultdict(list)
    for r in read("trades",dest):
        ledger[index(r)].append(r)
    details={}
    metrics={index(r):r for r in read("summary",dest)}
    for k,r in metrics.items():
        details[k]=verify(r,ledger[k],signals,independent)
    if len(details)!=(30 if independent else 102) or details.keys()!=ledger.keys():
        raise ValueError("Unexpected scenario count")
    idx=resample(len(list(months(START,END))))
    rows=[]
    for k,trial in details.items():
        label,mode,rule=k
        ref=label,mode,"original"
        base=details[ref]
        diff=attribute(base,trial)
        if independent and (diff[0] or diff[1]):
            raise ValueError("Independent calendar changed")
        if not math.isclose(diff[5],CAPITAL*(float(metrics[k]["net"])-float(metrics[ref]["net"])),abs_tol=1e-7):
            raise ValueError("Effects do not sum to total change")
        risk=[None]*4
        if label=="full":
            dates=sorted(base[2].keys()|trial[2].keys())
            risk=sensitivity(*({d:x[2].get(d,0.) for d in dates} for x in (base,trial)),idx)[:4]
        rows.append([*k,*diff,*risk])
    save_csv(dest/"audit.csv","period market rule removed added primary_delta midnight_delta impulse_pnl "
             "total_delta impulse_ex3 cagr_delta low high ex3",rows)
    print("Verified",len(rows),"ledgers")


if __name__=="__main__":
    run()
    run(True)
