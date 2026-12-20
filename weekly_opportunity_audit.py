"""Reconcile purchases, costs and week-by-week changes against the six-day account."""
import csv
import math
from collections import defaultdict
from datetime import date,datetime,timedelta

import numpy as np

from daily_consistency import periods,series
from engine import CAPITAL
from exit_sensitivity import resample
from report import save_csv
from response_check import read,selected
from weekly_opportunity import OUT


def verify_schedule(trades,signals,asset,delay):
    last=None
    for r in trades:
        day=date.fromisoformat(r["day"])
        entry=datetime.fromisoformat(r["entry_utc"])
        sale=datetime.fromisoformat(r["last_sale_utc"])
        if (entry.date()!=day or sale.date()!=day or sale<entry or float(r["residual"])>1e-12
                or not 0<=float(r["paid"])<math.inf):
            raise ValueError("Invalid settlement")
        if r["kind"]!="base":
            impulse=r["kind"]=="impulse"
            if last is not None and (day-last).days<(3 if impulse else 6):
                raise ValueError("Premature entry")
            if impulse:
                event=signals[day]
                pair=(event[asset] if asset!="BTC" else "BTC")+"USDT"
                if (entry!=datetime.fromisoformat(event["decision_utc"])+timedelta(minutes=delay)
                        or r["pair"]!=pair):
                    raise ValueError("Wrong response time or asset")
            elif r["kind"]!="extra" or (entry.hour,entry.minute)!=(19,46):
                raise ValueError("Wrong fallback time")
        if float(r["paid"])>0:
            last=day


def weeks(trades,stats):
    cash=list(series([(date.fromisoformat(r["day"]),float(r["paid"]),float(r["pnl"])) for r in trades],
                     date(2022,1,1),date(2026,12,1)))
    result={str(start):net for start,_,_,_,net in periods(cash,"week")}
    if (not math.isclose(cash[-1][-1]/CAPITAL-1,float(stats["net"]),abs_tol=1e-9)
            or sum(v>0 for v in result.values())!=int(stats["win_weeks"])
            or len(result)!=int(stats["weeks"])):
        raise ValueError("Unreconciled calendar")
    return result


def paired(before,after):
    if before.keys()!=after.keys() or not before:
        raise ValueError("Unmatched weeks")
    keys=sorted(before)
    wins=np.array([int(after[d]>0)-int(before[d]>0) for d in keys])
    idx=resample(len(keys),span=4)
    sample=wins[idx].sum(axis=1)
    return [int((wins>0).sum()),int((wins<0).sum()),*np.quantile(sample,[.05,.95])]


def run():
    signals=read("signals.csv")
    events={k:{date.fromisoformat(r["decision_utc"][:10]):r for r in selected(signals,k)}
            for k in ("up","first")}
    grouped=defaultdict(list)
    with (OUT/"trades.csv").open(encoding="utf-8") as file:
        for r in csv.DictReader(file):
            if r["period"]=="full":
                grouped[r["market"],r["rule"]].append(r)
    with (OUT/"summary.csv").open(encoding="utf-8") as file:
        stats={(r["market"],r["rule"]):r for r in csv.DictReader(file) if r["period"]=="full"}
    rows,calendar=[],[]
    for (mode,rule),trades in grouped.items():
        direction,_,asset=rule.partition("_")
        verify_schedule(trades,events.get(direction,{}),asset,3 if mode=="late" else 1)
        current=weeks(trades,stats[mode,rule])
        before=weeks(grouped[mode,"reserve"],stats[mode,"reserve"])
        calendar.extend([mode,rule,d,before[d],v] for d,v in current.items())
        pnl=defaultdict(list)
        for r in trades:
            pnl[r["kind"]].append(float(r["pnl"]))
        profits=sorted(pnl["impulse"])
        rows.append([mode,rule,*paired(before,current),math.fsum(profits),math.fsum(profits[:-3]),
                     math.fsum(pnl["extra"]),math.fsum(pnl["base"])])
        print(*[round(v,3) if isinstance(v,float) else v for v in rows[-1]])
    save_csv(OUT/"audit.csv","market rule gained_weeks lost_weeks p05 p95 impulse_usdt "
             "impulse_ex3 fallback_usdt primary_usdt",rows)
    save_csv(OUT/"weeks.csv","market rule monday original revised",calendar)


if __name__=="__main__":
    run()
