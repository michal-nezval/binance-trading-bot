"""Reconcile each trend experiment, including the effect on subsequent primary orders."""
import csv
import math
from collections import defaultdict
from datetime import datetime

from engine import CAPITAL
from exit_sensitivity import resample,sensitivity
from regime_test import START,END
from report import save_csv
from spot_archive import months
from weekly_trend import OUT,GROUPS,PICKS,EXITS


def read(name,root=OUT):
    with (root/(name+".csv")).open(encoding="utf-8") as file:
        yield from csv.DictReader(file)


def index(r):
    return tuple(r[k] for k in ("period","market","group","pick","policy"))


def audit(ref,trades,signals):
    period,market,group,pick,policy=index(ref)
    target=EXITS.get(policy,{}).get("target")
    if policy in EXITS:
        policy="between"
    last=None
    cash=CAPITAL
    pnl=defaultdict(list)
    orders=defaultdict(list)
    by_day=defaultdict(list)
    for r in trades:
        if float(r["unsold"]) or index(r)!=index(ref):
            raise ValueError("Invalid ledger")
        by_day[r["day"]].append(r)
    daily={}
    for d,rows in sorted(by_day.items()):
        day=datetime.fromisoformat(d).toordinal()
        start=cash
        previous=""
        for r in rows:
            paid,x=float(r["paid"]),float(r["pnl"])
            if not paid:
                if x:
                    raise ValueError("Profit without purchase")
                continue
            kind=r["kind"]
            if (r["entry"][:10]!=d or not r["entry"]<=r["sale"] or r["sale"][:10]!=d
                    or previous>=r["entry"] or (r["extra"]=="1")!=(kind!="base")):
                raise ValueError("Invalid chronology")
            if kind!="base":
                if r["entry"][11:]!="00:16" or paid>cash*.0125+1e-7:
                    raise ValueError("Invalid midnight purchase")
                slot=(period=="2021",d,group,pick)
                due=last is None or day-last>=6
                chosen=slot in signals and (policy=="both" or due==(policy=="replace"))
                if chosen:
                    if kind!="impulse" or signals[slot]!=r["pair"] or (r["reason"]=="target" and not target):
                        raise ValueError("Incorrect trend purchase")
                elif not due or kind!="extra":
                    raise ValueError("Incorrect fallback")
                previous=r["sale"]
            if policy!="between" or kind!="impulse":
                last=day
            pnl[kind].append((d,x))
            orders[kind].append((d,r["entry"],r["pair"]))
            cash+=x
        daily[d]=cash/start-1
    for kind,key in (("base","primary"),("extra","midnight"),("impulse","trend")):
        if not math.isclose(math.fsum(x for _,x in pnl[kind]),float(ref[key+"_pnl"]),abs_tol=1e-8):
            raise ValueError("Inconsistent component P&L")
    if not math.isclose(cash/CAPITAL-1,float(ref["net"]),abs_tol=1e-8):
        raise ValueError("Inconsistent account balance")
    return daily,pnl,orders


def run(exits=False):
    root=OUT/"exits" if exits else OUT
    signals={(r["dataset"]=="2021",r["slot"][:10],r["group"],r["pick"]):r["pair"] for r in read("signals",root)}
    trades=defaultdict(list)
    for r in read("trades",root):
        trades[index(r)].append(r)
    refs={index(r):r for r in read("summary",root)}
    if trades.keys()!=refs.keys() or len(refs)!=6*(1+(len(EXITS) if exits else len(GROUPS)*len(PICKS)*3)):
        raise ValueError("Incomplete scenario set")
    verified={k:audit(ref,trades[k],signals) for k,ref in refs.items()}
    if exits:
        for r in read("summary"):
            label,mode,group,pick,policy=index(r)
            if (group,pick,policy)==("fast","leader","between"):
                check=refs[label,mode,group,pick,"day"]
                if any(check[k]!=r[k] for k in ("net","dd","wins","trend_pnl","trend_days")):
                    raise ValueError("Reference exit replay mismatch")
    idx=resample(len(list(months(START,END))))
    results=[]
    years=[]
    for key,(daily,pnl,orders) in verified.items():
        label,mode,group,pick,policy=key
        baseline=label,mode,"original","none","none"
        original,prior,base_orders=verified[baseline]
        if base_orders["base"]!=orders["base"] or (exits or policy=="between") and base_orders["extra"]!=orders["extra"]:
            raise ValueError("Changed protected purchases")
        if exits and policy!="none" and orders["impulse"]!=verified[label,mode,group,pick,"day"][2]["impulse"]:
            raise ValueError("Changed test purchase dates")
        delta=[math.fsum(x for _,x in pnl[k])-math.fsum(x for _,x in prior[k]) for k in ("base","extra","impulse")]
        if not math.isclose(sum(delta),CAPITAL*(float(refs[key]["net"])-float(refs[baseline]["net"])),abs_tol=1e-7):
            raise ValueError("Attribution does not reconcile")
        stats=[None]*4
        if label=="full":
            dates=sorted(original.keys()|daily.keys())
            stats=sensitivity(*({d:x.get(d,0.) for d in dates} for x in (original,daily)),idx)[:4]
        results.append([*key,*delta,math.fsum(delta),*stats])
        for year in sorted({d[:4] for d in daily}):
            events=[x for d,x in pnl["impulse"] if d[:4]==year]
            years.append([*key,year,len(events),sum(x>0 for x in events),math.fsum(events),
                          math.fsum(max(x,0) for x in events),math.fsum(min(x,0) for x in events)])
    fields="period market group pick policy "
    save_csv(root/"audit.csv",fields+"primary_change midnight_change trend total_change cagr_change low high ex3",results)
    save_csv(root/"years.csv",fields+"year n wins pnl gains losses",years)
    print("Verified",len(results),"ledgers")


if __name__=="__main__":
    run()
    if (OUT/"exits/summary.csv").exists():
        run(True)
