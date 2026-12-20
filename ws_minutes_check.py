"""Reconcile minute outcomes and compare signals with observed L2 on the same panel."""
import csv
import math
from collections import defaultdict
from datetime import date,timedelta

from market import stamp
from report import save_csv
from ws_bounce import DAYS,FRESH,FOLDER,MARKETS
from ws_minutes import read,signals,simulate,ASSETS,OUT,RULES,MINUTE,CAPITAL


def rows(path):
    with path.open(encoding="utf-8-sig",newline="") as file:
        return list(csv.DictReader(file))


def check(condition):
    if not condition:
        raise ValueError("Reconciliation failed")


def validate():
    raw=rows(OUT/"trades.csv")
    days=rows(OUT/"days.csv")
    weeks=rows(OUT/"weeks.csv")
    totals=rows(OUT/"summary.csv")
    out=[]
    for rule in RULES:
        name=rule.name
        account=[r for r in raw if r["rule"]==name]
        cash=peak=CAPITAL
        worst=0.
        eligible=0
        ledger=defaultdict(list)
        fees=optimistic=0.
        for r in account:
            day=r["day_utc"]
            minute=stamp(day)//MINUTE
            sig,buy,decision,sale=[int(r[k]) for k in ("signal_min","entry_min","decision_min","exit_min")]
            check(sig+minute>=eligible and sig<1375 and sig+rule.delay==buy<decision<=buy+60)
            check(decision+rule.delay<=sale<1440 and len(ledger[day])<3)
            eligible=minute+sale+30
            cost,proceeds=float(r["cost"]),float(r["proceeds"])
            check(0<cost<=.0125*cash+1e-8)
            pnl=proceeds-cost
            check(abs(pnl-float(r["net_usdt"]))<1e-8)
            ledger[day].append(pnl)
            gross=proceeds/(.999*(1-rule.slip))-cost/(1.001*(1+rule.slip))
            check(abs(gross-float(r["gross_usdt"]))<1e-8)
            fees+=proceeds/(1-rule.slip)-cost/(1+rule.slip)
            optimistic+=max(pnl,0) if float(r["max_participation"])>.01 else pnl
            cash+=pnl
            peak=max(cash,peak)
            worst=max(worst,1-cash/peak)
        calendar={}
        for r in days:
            if r["rule"]!=name:
                continue
            key=r["day_utc"]
            values=ledger[key]
            check(len(values)==int(r["trades"]) and abs(sum(values)-float(r["net_usdt"]))<1e-8)
            calendar[date.fromisoformat(key)]=sum(values)
        computed={d:sum(calendar[d+timedelta(days=i)] for i in range(7)) for d in calendar
                  if d.weekday()==0 and all(d+timedelta(days=i) in calendar for i in range(7))}
        saved={date.fromisoformat(r["monday_utc"]):float(r["net_usdt"]) for r in weeks if r["rule"]==name}
        check(computed.keys()==saved.keys() and all(abs(v-saved[d])<1e-8 for d,v in computed.items()))
        summary,=[r for r in totals if r["rule"]==name and r["period"]=="all"]
        check(abs(cash-CAPITAL-float(summary["net_usdt"]))<1e-6)
        check(sum(v>0 for v in computed.values())==int(summary["profitable_weeks"]))
        out.append([name,len(computed),cash,worst,fees,optimistic])
        print(out[-1])
    save_csv(OUT/"audit.csv","rule full_weeks final_usdt close_drawdown fee_only_fixed_trades "
             "forgive_thin_losses_fixed_trades",out)


def match():
    original=rows(FOLDER/"trades.csv")
    output=[]
    entries=[]
    for day in sorted((*DAYS,*FRESH)):
        base=[r for r in original if r["day"]==day and r["rule"]=="account23"]
        bars={ASSETS.index(a):read(a,day[:7])[:1440] for a in MARKETS}
        masks={k:signals(v[None,:,:]) for k,v in bars.items()}
        for rule in RULES[:2]:
            events=sorted((int(i),a) for a,m in masks.items() for i in m[int(rule.flow)][0].nonzero()[0])
            orders,_,_=simulate(bars,events,rule,CAPITAL,0)
            hits=0
            for r in base:
                distances=[abs(stamp(day)+t*MINUTE-int(r["signal_ms"]))/1000 for a,t,*_ in orders if a==r["asset"]]
                closest=min(distances,default=None)
                hits+=closest is not None and closest<=300
                entries.append([day,rule.name,r["asset"],r["signal_ms"],closest])
            output.append([day,rule.name,len(base),len(orders),hits,sum(float(r["net_usdt"]) for r in base),
                           sum(o[-2] for o in orders)])
            print(output[-1])
    save_csv(OUT/"overlap.csv","day rule l2_orders minute_orders same_asset_within_5m l2_net minute_net",output)
    save_csv(OUT/"alignment.csv","day rule asset l2_signal_ms nearest_minute_signal_seconds",entries)


if __name__=="__main__":
    validate()
    match()
