"""Rebuild account 21 from fresh cash on exactly the dates used for account 20."""
import csv
import math
import statistics

import numpy as np

from book_stress import profile,engine
from daily_switch import evaluate
from december_check import prices,BOUNDARY,END
from engine import CAPITAL
from exits import MARKETS
from market import STEP,utc
from midnight_extensions import sample
from midnight_profit import cases
from midnight_starts import OUT as REF,windows
from prior_size import sizing
from report import save_csv
from rotation_data import panel,POOL
from spot_archive import ASSETS,DAY
from trend_risk import OUT,prepare,policy
from weekly_replay import activity
from weekly_trend import regime
from weekly_trend_audit import read
from weekly_windows import gaps

HEADER=("market start end_exclusive net dd net_ex3 extra_net trend_net trend_pnl trend_trades trend_wins "
        "weeks active wins losses gaps max_hours first_buy base_net base_dd base_extra_net base_wins base_gaps "
        "net_delta win_delta")


def replay(plan,trend,bars,mode,executor,left,right,options):
    parts=[]
    stats,log=evaluate(plan,trend,bars,mode,left,right=right,parts=parts,
                       size_rule=sizing("half_evening",set()),base_executor=executor,extra_executor=executor,
                       **options)
    if stats[9] or stats[10]:
        raise ValueError("Unsettled order or schedule conflict")
    (weeks,active,wins,losses,*_),_=activity(log,left,right)
    spacing=[r[2] for r in gaps(log)]
    orders={d:r for d,k,r,n in parts if n and k=="impulse"}
    extra=[r for r in log if r[5] and r[1] and r[0] in orders]
    pnl=math.fsum(r[-1] for r in extra)
    if len(orders)!=len(extra) or sum(x>0 for x in orders.values())!=sum(r[-1]>0 for r in extra):
        raise ValueError("Trend sales mismatch")
    return [stats[3],stats[5],stats[11],stats[6],math.prod(1+x for x in orders.values())-1,pnl,
            len(extra),sum(r[-1]>0 for r in extra),weeks,active,wins,losses,
            sum(x>168 for x in spacing),max(spacing,default=0),next((r[3] for r in log if r[5]),"")]


def pair(mode,left,right,values,base):
    if (utc(left)[:10]!=base["start"] or utc(right)[:10]!=base["end_exclusive"] or mode!=base["market"]
            or values[8]!=int(base["weeks"]) or values[14]!=base["first_buy"]):
        raise ValueError("Unpaired starting conditions")
    return [mode,base["start"],base["end_exclusive"],*values,float(base["net"]),float(base["dd"]),
            float(base["extra_net"]),int(base["wins"]),int(base["gap_count"]),
            values[0]-float(base["net"]),values[10]-int(base["wins"])]


def summarize(rows):
    if not rows or len({r["start"] for r in rows})!=len(rows):
        raise ValueError("Duplicate or missing starts")
    def n(test):
        return sum(test(r) for r in rows)
    def dist(k):
        values=[r[k] for r in rows]
        return min(values),statistics.median(values),max(values)
    return [len(rows),n(lambda r:r["net"]>0),*dist("net"),max(r["dd"] for r in rows),
            n(lambda r:r["net"]>=.30 and r["dd"]<=.20),n(lambda r:r["net_ex3"]>0),
            n(lambda r:r["extra_net"]>0),n(lambda r:r["trend_net"]>0),
            n(lambda r:r["weeks"]==r["active"]),n(lambda r:r["gaps"]==0),
            n(lambda r:r["net_delta"]>0),*dist("net_delta"),
            n(lambda r:r["win_delta"]>0),n(lambda r:r["win_delta"]<0),*dist("win_delta"),
            n(lambda r:r["net_delta"]>0 and r["win_delta"]>=0)]


def december():
    data=prices(False)
    a=np.concatenate((panel()[:6,[POOL.index(x) for x in ASSETS],-31*96:],data[:,:,96:]),axis=2)
    observations=[]
    for day in range(BOUNDARY,END,DAY):
        k=31*96+(day-BOUNDARY)//STEP
        prices31=a[3,0,k-1-30*96:k:96]
        event=regime(prices31)
        if event and event[0]=="fast":
            raise ValueError("A December trend signal requires minute bars")
        observations.append([utc(day)[:10],prices31[-1]/prices31[-8]-1,prices31[-1]/prices31[0]-1,
                             event[0] if event else "none"])
    plan,trend,bars,left,right=sample(False)
    if (left,right)!=(BOUNDARY,END) or trend or len(plan)!=len(observations):
        raise ValueError("Incomplete December session")
    rows=[]
    for mode in MARKETS[:2]:
        for offset in range(6):
            start=left+offset*DAY
            results=[replay(plan,trend,bars,mode,None,start,right,policy(plan,{},{},k))
                     for k in ("original","own_cooldown")]
            if results[0]!=results[1]:
                raise ValueError("Unexpected divergence in December")
            r=results[1]
            rows.append([mode.label,utc(start)[:10],utc(right)[:10],r[0],r[0]*CAPITAL,r[1],r[6],r[10],r[8]])
    save_csv(OUT/"december-signals.csv","day week month regime",observations)
    save_csv(OUT/"december.csv","market start end_exclusive net pnl dd trend_trades wins weeks",rows)
    print("December",[(r[0],r[1],round(r[4],2)) for r in rows],flush=True)


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    december()
    _,left,right,plan,trend,bars,data,names,origin=next(cases())
    targets,flags=prepare(plan,data,names,origin,bars)
    options=policy(plan,targets,flags,"own_cooldown")
    with (REF/"starts.csv").open(encoding="utf-8") as file:
        refs={(r["market"],r["start"]):r for r in csv.DictReader(file)}
    checks={r["market"]:r for r in read("summary",OUT) if r["period"]=="full" and r["rule"]=="own_cooldown"}
    params=profile()
    rows,results=[],[]
    for mode in MARKETS[:2]:
        m=mode.label
        def replay_window(a,b):
            executor=engine("stress" if m=="thin" else "original",params,{},trend,[])
            return replay(plan,trend,bars,mode,executor,a,b,options)
        values=replay_window(left,right)
        for i,k in ((0,"net"),(1,"dd"),(3,"extra_net"),(5,"trend_pnl"),(6,"trend_days"),(10,"wins")):
            if not math.isclose(values[i],float(checks[m][k]),abs_tol=1e-8):
                raise ValueError("Account 21 reference mismatch "+k)
        group=[]
        for _,_,a,b in windows(left,right):
            r=pair(m,a,b,replay_window(a,b),refs.pop((m,utc(a)[:10])))
            rows.append(r)
            group.append(dict(zip(HEADER.split(),r,strict=True)))
            if len(group)%60==0:
                print(m,len(group),flush=True)
        results.append([m,*summarize(group)])
        print(results[-1],flush=True)
        save_csv(OUT/"starts.csv",HEADER,rows)
        save_csv(OUT/"annual.csv","market starts positive worst median best deepest target positive_ex3 "
                 "positive_extra positive_trend all_weeks within_168 ahead delta_min delta_median delta_max "
                 "wins_more wins_less wins_delta_min wins_delta_median wins_delta_max ahead_no_fewer_wins",results)
    if refs:
        raise ValueError("Unmatched starts")


if __name__=="__main__":
    run()
