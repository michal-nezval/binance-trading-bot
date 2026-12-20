"""Reconcile primary-only and weekly schedules from sale amounts and calendar dates."""
import csv
import math
from datetime import date,datetime,timedelta
from functools import lru_cache
import numpy as np

from midnight_counterfactual import OUT,ROOT,CAPITAL,FIRST,SPLIT,LAST,utc,RULES
from report import save_csv
from minute_spot import read as minute_month

ONE=timedelta(days=1)
SEVEN=7*ONE


def read(path):
    with path.open(encoding="utf-8-sig",newline="") as file:
        return list(csv.DictReader(file))


def verify(test):
    if not test:
        raise ValueError("Inconsistent historical ledger")


def replay(rows,rule,start,end):
    verify(rule in (*RULES,"defer"))
    daily={}
    last=None
    for r in rows:
        day=date.fromisoformat(r["day"])
        paid,pnl=float(r["paid"]),float(r["pnl"])
        verify(start<=day<end and float(r["unsold"])==0 and math.isfinite(pnl))
        if not paid:
            verify(pnl==0)
            continue
        entry,sale=map(datetime.fromisoformat,(r["entry"],r["sale"]))
        verify(0<paid<math.inf and entry.date()==day==sale.date() and entry<=sale and (not last or last<=day))
        if r["extra"]=="1":
            verify(rule!="primary")
            if rule=="sunday":
                verify(day.weekday()==6 and (last is None or day-last>=SEVEN))
            else:
                verify(last is None or day-last>=(6 if rule in ("account20","defer") else 7)*ONE)
        last=day
        daily.setdefault(day,[]).append(r)
    cash=CAPITAL
    current=start
    weeks={}
    while current<end:
        if current.weekday()==0:
            opening=cash
            main=extra=0
        for r in daily.get(current,()):
            if r["extra"]=="1":
                verify(float(r["paid"])<=.0125*cash+1e-7)
            if current-timedelta(days=current.weekday())>=start:
                if r["extra"]=="1":
                    extra+=1
                else:
                    main+=1
            cash+=float(r["pnl"])
        if current.weekday()==6 and current-6*ONE>=start:
            weeks[(current-6*ONE).isoformat()]=(main,extra,(cash-opening)/opening)
        current+=ONE
    return cash,weeks


def verify_deferred():
    """Reconstruct filled sixth-day deferrals from completed minute closes."""
    data=read(OUT/"defer_trades.csv")
    summary=read(OUT/"defer.csv")
    checks=[]
    @lru_cache(maxsize=12)
    def closing(asset,month):
        return minute_month(asset,month)[:,3].copy()
    def at(day,asset,i):
        return closing(asset,day.isoformat()[:7])[(day.day-1)*1440+i]
    for market in ("normal","thin"):
        for period in ("full","recent"):
            trades=[r for r in data if (r["market"],r["period"],r["rule"])==(market,period,"defer")]
            ref,=[r for r in summary if (r["market"],r["period"],r["rule"])==(market,period,"defer")]
            start=date.fromisoformat(utc(FIRST if period=="full" else SPLIT)[:10])
            end=date.fromisoformat(utc(LAST)[:10])
            cash,weeks=replay(trades,"defer",start,end)
            verify(abs(cash-CAPITAL-float(ref["pnl"]))<1e-6 and sum(w[2]>0 for w in weeks.values())==int(ref["wins"]))
            last=None
            for r in trades:
                if not float(r["paid"]):
                    continue
                day=date.fromisoformat(r["day"])
                if r["extra"]=="1" and last and day-last==6*ONE:
                    asset=r["pair"][:-4]
                    before=at(day-ONE,asset,1439)
                    after=at(day,asset,14)
                    verify(after>=before>0)
                    checks.append([market,period,day,asset,before,after,r["entry"]])
                last=day
    verify(bool(checks))
    save_csv(OUT/"defer_check.csv","market period day asset prior_close close_0015 entry",checks)
    print(len(checks),"sixth-day fills checked")


def paired(before,after):
    """Circular 13-week blocks sampled in pairs. Partial edge weeks are excluded."""
    if len(before)!=len(after) or len(before)<13:
        raise ValueError("Insufficient aligned weeks")
    n=len(before)
    diff=np.log1p(after)-np.log1p(before)
    starts=np.random.default_rng(20261219).integers(n,size=(5000,math.ceil(n/13)))
    indices=((starts[...,None]+np.arange(13))%n).reshape(len(starts),-1)[:,:n]
    samples=np.expm1(diff[indices].sum(axis=1))
    return [math.expm1(diff.sum()),*np.quantile(samples,[.05,.95])]


def run():
    summaries=read(OUT/"summary.csv")
    ledger=read(OUT/"trades.csv")
    weekly=read(OUT/"weeks.csv")
    original=read(ROOT/"trades.csv")
    rows=[]
    for market in ("normal","thin"):
        for period in ("full","recent"):
            start=date.fromisoformat(utc(FIRST if period=="full" else SPLIT)[:10])
            end=date.fromisoformat(utc(LAST)[:10])
            for rule in RULES:
                def subset(data):
                    return [r for r in data if (r["market"],r["period"],r["rule"])==(market,period,rule)]
                info,=subset(summaries)
                trades=subset(ledger)
                if rule=="account20":
                    ref=[r for r in original if (r["market"],r["period"],r["slot"],r["hold"])==(market,period,"0","close")]
                    verify(len(ref)==len(trades) and all(all(a[k]==v for k,v in b.items() if k!="rule")
                           for a,b in zip(ref,trades)))
                cash,weeks=replay(trades,rule,start,end)
                verify(abs(cash-float(info["final_usdt"]))<1e-6 and len(weeks)==int(info["weeks"]))
                reported=subset(weekly)
                verify(len(reported)==len(weeks))
                for (monday,(p,e,g)),w in zip(weeks.items(),reported):
                    verify(monday==w["monday"] and (p,e)==(int(w["main"]),int(w["extra"])) and abs(g-float(w["net"]))<1e-10)
                returns=[v[2] for v in weeks.values()]
                for threshold,key in ((0,"wins"),(.0001,"positive_1bp"),(.001,"positive_10bp")):
                    verify(sum(v>0 if not threshold else v>=threshold for v in returns)==int(info[key]))
                if rule=="primary":
                    baseline=returns
                    base_cash=cash
                    base_weeks=weeks
                verify(abs(cash-base_cash-float(info["delta_usdt"]))<1e-6)
                added=[d for d in weeks if weeks[d][2]>0>=base_weeks[d][2]]
                extra_only=[v for p,e,v in weeks.values() if e and not p]
                verify(len(added)==int(info["gained"]))
                rows.append([market,period,rule,len(extra_only),sum(x>0 for x in extra_only),
                             sum(base_weeks[d][0]==0 for d in added),
                             sum(weeks[d][2]>=.001 and base_weeks[d][2]<.001 for d in weeks),
                             *paired(baseline,returns)])
    save_csv(OUT/"audit.csv","market period rule extra_only_weeks extra_only_wins gained_from_idle "
             "gained_10bp relative_return p05 p95",rows)
    for r in rows:
        if r[2]=="account20":
            print(r)


if __name__=="__main__":
    run()
    verify_deferred()
