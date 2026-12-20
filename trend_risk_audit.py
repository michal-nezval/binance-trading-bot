"""Verify the live trend rule against historical signals and reconcile actual paper schedules."""
import json
import math
import sqlite3
from collections import defaultdict
from contextlib import closing

import numpy as np

import regime
from engine import CAPITAL
from market import STEP,stamp,utc
from regime_test import ORIGIN,FIRST,LAST
from report import save_csv
from rotation_data import panel,POOL
from rsi_2021 import ORIGIN as PAST,BEGIN
from spot_archive import ASSETS,DAY
from strength_plan import btc_closes
from trend_risk import OUT,RULES,affected
from weekly_trend import regime as classify,TRADABLE
from weekly_trend_audit import read


def check_signals():
    actual={(r["dataset"],stamp(r["slot"][:10])):r["pair"] for r in read("signals",OUT)}
    checked=0
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE TABLE daily_regime(day INTEGER PRIMARY KEY,closes TEXT)")
        for key,data,names,origin,left,right in (
                ("full",panel(),POOL,ORIGIN,FIRST,LAST),
                ("2021",np.load("data/flow_main.npy",mmap_mode="r")[:,:,:365*96],ASSETS,PAST,BEGIN,FIRST)):
            btc=btc_closes(data[3,names.index("BTC")],origin)
            for d in range(left,right,DAY):
                k=(d-origin)//STEP
                closes={a:data[3,names.index(a),k-1-30*96:k:96].tolist() for a in ASSETS}
                closes["BTC"]=btc[k-1-30*96:k:96].tolist()
                if not all(0<x<math.inf for v in closes.values() for x in v):
                    # Halt-day gaps outside the required week can prevent a complete live fixture.
                    if (key,d) not in actual:
                        continue
                    if any(not 0<x<math.inf for a in TRADABLE for x in (closes[a][-1],closes[a][-8])):
                        raise ValueError("Missing daily ranking input")
                    moves=(closes["BTC"][-1]/closes["BTC"][-8]-1,closes["BTC"][-1]/closes["BTC"][0]-1)
                    s=regime.strength(closes["BTC"])
                    got=regime.fast_leader(regime.Regime(*moves,(),(),s.week,s.month),closes)
                else:
                    db.execute("INSERT INTO daily_regime VALUES(?,?)",(d,json.dumps(closes)))
                    got=regime.today(db,d).fast_leader
                    checked+=1
                state=classify(closes["BTC"])
                if bool(got)!=bool(state and state[0]=="fast"):
                    raise ValueError("Mismatched trend day "+utc(d))
                if (key,d) in actual and actual.pop((key,d))!=got+"USDT":
                    raise ValueError("Different market on "+utc(d))
    if actual:
        raise ValueError("Unverified historical markets")
    return checked


def validate(ref,rows):
    cash=CAPITAL
    last=None
    stops={}
    original=[]
    trend=[]
    for row in rows:
        day,extra,pair,entry,sale,paid,reason,remaining,gain,kind=row
        if remaining or (not paid and gain):
            raise ValueError("Unsettled order")
        if not paid:
            continue
        if day!=entry[:10] or day!=sale[:10] or entry>sale:
            raise ValueError("Invalid execution day")
        d=stamp(day)//DAY
        if kind=="impulse":
            if not extra or last is None or not 1<=d-last<=5 or paid>cash*.0125+1e-7:
                raise ValueError("Invalid supplemental purchase")
            if ref["rule"]=="own_cooldown" and pair in stops and d-stops[pair]<=7:
                raise ValueError("Premature repeat purchase")
            if reason=="stop":
                stops[pair]=d
            trend.append(gain)
        else:
            if extra and last is not None and d-last<6:
                raise ValueError("Premature scheduled purchase")
            original.append((entry,pair))
            last=d
        cash+=gain
    if (len(trend)!=int(ref["trend_days"]) or sum(x>0 for x in trend)!=int(ref["trend_wins"])
            or not math.isclose(math.fsum(trend),float(ref["trend_pnl"]),abs_tol=1e-8)
            or not math.isclose(cash/CAPITAL-1,float(ref["net"]),abs_tol=1e-8)):
        raise ValueError("Inconsistent performance")
    return original


def run():
    checked=check_signals()
    logs=defaultdict(list)
    for r in read("trades",OUT):
        logs[r["period"],r["market"],r["rule"]].append([r["day"],int(r["extra"]),r["pair"],r["entry"],
             r["sale"],float(r["paid"]),r["reason"],float(r["unsold"]),float(r["pnl"]),r["kind"]])
    refs={(r["period"],r["market"],r["rule"]):r for r in read("summary",OUT)}
    if refs.keys()!=logs.keys() or len(refs)!=6*len(RULES):
        raise ValueError("Incomplete ledgers")
    baseline={}
    impact=[]
    for (period,market,rule),ref in refs.items():
        key=period,market
        orders=validate(ref,logs[period,market,rule])
        if baseline.setdefault(key,orders)!=orders:
            raise ValueError("Changed original fills")
        if rule=="shared":
            impact.extend([*key,*r] for r in affected(logs[period,market,"shared"],logs[period,market,"separate"]))
    save_csv(OUT/"stops.csv","period market stop_day pair loss primary_day lag shared_paid separate_paid "
             "shared_pnl separate_pnl change",impact)
    print(checked,"complete dates,",len(list(read("signals",OUT))),"historical signals,",len(refs),"ledgers")


if __name__=="__main__":
    run()
