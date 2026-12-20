"""Reconcile wave budgets, settled cash and weeks, then isolate the shared cooldown effect."""
import math
from collections import defaultdict
from datetime import date,timedelta
from itertools import groupby

from midnight_wave_risk import OUT,rows
from report import save_csv


def check(ok):
    if not ok:
        raise ValueError("Second wave risk audit failed")


def key(r):
    return r["period"],r["market"],r["rule"]


def check_book(path):
    ledgers=defaultdict(list)
    calendars=defaultdict(list)
    for r in rows(path/"ledger.csv"):
        ledgers[key(r)].append(r)
    for r in rows(path/"weeks.csv"):
        calendars[key(r)].append(r)
    raw=rows(path/"orders.csv")
    orders={(*key(r),r["entry"]):r for r in raw}
    check(len(orders)==len(raw))
    result={}
    for s in rows(path/"summary.csv"):
        k=key(s)
        check(k not in result)
        cash=10000.
        pnl=[]
        weekly=defaultdict(float)
        primary={}
        stops=set()
        overshoots=0
        negative=0
        for day,items in groupby(ledgers.pop(k),lambda r:r["day"]):
            batch=list(items)
            today=date.fromisoformat(day)
            monday=today-timedelta(days=today.weekday())
            for i,r in enumerate(batch):
                net,paid=float(r["pnl"]),float(r["paid"])
                check(float(r["unsold"])==0 and r["sale"][:10]==day)
                if r["extra"]=="0":
                    primary[r["entry"],r["pair"]]=paid,net
                elif i>0:
                    check(i==1 and batch[0]["extra"]=="1" and batch[0]["reason"]=="target")
                    second=orders.pop((*k,r["entry"]))
                    gain=float(batch[0]["pnl"])
                    check(batch[0]["sale"]==second["first_sale"]<second["decision"]<r["entry"]<r["sale"])
                    check(batch[0]["pair"]==second["pair"]==r["pair"] and second["sale"]==r["sale"])
                    check(float(second["last_close"])<=float(second["reference"]))
                    check(gain==float(second["first_net"])>0 and net==float(second["net"]))
                    check(0<paid==float(second["paid"])<=.0125*cash+1e-7)
                    if k[2]=="budget":
                        gross=paid/1.001/1.002
                        expected_sale=gross*.991*.999*.998
                        check(paid-expected_sale<=gain+1e-7)
                    if r["reason"]=="stop":
                        stops.add((today,r["pair"]))
                        overshoots+=int(-net>gain+1e-9)
                    negative+=int(net+gain<0)
                    pnl.append(net)
                cash+=net
                weekly[monday.isoformat()]+=net
        weeks=calendars.pop(k)
        check(len(weeks)==int(s["weeks"]) and sum(weekly[r["monday"]]>0 for r in weeks)==int(s["wins"]))
        check(all(abs(weekly[r["monday"]]-float(r["pnl"]))<1e-7 for r in weeks))
        check(abs(cash-float(s["final_usdt"]))<1e-7 and abs(sum(pnl)-float(s["direct"]))<1e-7)
        check(len(pnl)==int(s["second_trades"]) and negative==int(s["negative_pairs"]))
        check(len(stops)==int(s["stops"]) and sum(x>0 for x in pnl)==int(s["second_wins"]))
        result[k]=cash,primary,stops,sum(pnl),overshoots,int(s["wins"])
    check(not orders and not ledgers and not calendars)
    for k,(cash,primary,*_) in result.items():
        _,base,*_=result[(*k[:2],"cash")]
        check(primary.keys()==base.keys())
    return result


def run():
    common=check_book(OUT)
    separate=check_book(OUT/"separate")
    check(common.keys()==separate.keys())
    details=[]
    summary=[]
    for k,(cash,main,stops,direct,over,wins) in common.items():
        other,alternative,_,second,other_over,independent_wins=separate[k]
        check(main.keys()==alternative.keys())
        base=(*k[:2],"cash")
        shared_delta=cash-common[base][0]
        separate_delta=other-separate[base][0]
        related=0
        for (entry,pair),(cost,pnl) in main.items():
            today=date.fromisoformat(entry[:10])
            matching=[day for day,asset in stops if asset==pair and 1<=(today-day).days<=7]
            if matching:
                other_cost,other_pnl=alternative[entry,pair]
                details.append([*k,entry,pair,max(matching),cost,other_cost,pnl,other_pnl])
                related+=1
        summary.append([*k,direct,second,shared_delta,separate_delta,shared_delta-separate_delta,
                        other-cash,wins,independent_wins,related,over,other_over])
    save_csv(OUT/"spillover.csv","period market rule shared_direct separate_direct shared_delta separate_delta "
             "delta_difference separate_minus_shared shared_wins separate_wins exposed_main shared_stop_overruns "
             "separate_stop_overruns",summary)
    save_csv(OUT/"subsequent.csv","period market rule main_entry pair last_second_stop shared_paid "
             "separate_paid shared_pnl separate_pnl",details)
    print(len(summary)*2,"account paths reconciled")


if __name__=="__main__":
    run()
