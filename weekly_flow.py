"""Move a fallback forward by one or two days using only pre-midnight spot data."""
import csv
import math
import numpy as np

from book_stress import engine,profile
from daily_switch import evaluate
from exits import MARKETS
from market import STEP,utc
from midnight_profit import cases
from midnight_risk import OUT as ROOT
from prior_size import sizing
from report import save_csv
from spot_archive import DAY
from weekly_session import attribution
from weekly_windows import gaps

OUT=ROOT.parent/"flow"
RULES=("original","four","drop","buyers","both")


def signals(prior):
    """Relative 4h fall vs BTC, then a flip to active buyers on higher hourly volume."""
    if (prior.shape!=(6,2,96) or not np.isfinite(prior).all() or np.min(prior[:4])<=0
            or np.min(prior[4:])<0 or (prior[5]>prior[4]).any()):
        raise ValueError("Invalid closed-day inputs")
    asset,btc=prior[3]
    change=math.log(asset[-1]/asset[-17])
    excess=change-math.log(btc[-1]/btc[-17])
    history=np.diff(np.log(np.r_[prior[0,0,0],asset[:-16]]/np.r_[prior[0,1,0],btc[:-16]]))
    typical=math.sqrt(float(np.square(history).sum())/5)
    volume,buy=prior[4:,0,-16:]
    first,last=volume[:-4].sum(),volume[-4:].sum()
    drop=change<0 and excess< -typical
    flip=first>0 and last>first/3 and buy[:-4].sum()<first/2 and buy[-4:].sum()>last/2
    return bool(drop),bool(flip)


def choices(plan,data,names,origin):
    result={}
    for group in plan:
        for t,b,p in group:
            if p is None:
                continue
            o,=b
            k=(t-STEP-origin)//STEP
            if k<96 or t%DAY!=STEP or p.name!="extra" or o.time!=t:
                raise ValueError("Unexpected fallback time")
            result[t]=signals(data[:6,[names.index(o.pair[:-4]),names.index("BTC")],k-96:k])
    return result


def qualify(rule,flags,t,last):
    if rule not in RULES or t%DAY!=STEP or (last is not None and last>=t):
        raise ValueError("Invalid weekly decision")
    age=6 if last is None else t//DAY-last//DAY
    if age>=6:
        return "scheduled"
    if age<4:
        return ""
    drop,buyers=flags[t]
    ok={"four":True,"original":False,"drop":drop,"buyers":buyers,"both":drop and buyers}
    return "early" if ok[rule] else ""


def run():
    params=profile()
    with (ROOT/"targets.csv").open(encoding="utf-8") as file:
        refs={(r["period"],r["market"]):r for r in csv.DictReader(file) if r["rule"]=="original"}
    rows,trades=[],[]
    for label,left,right,plan,trend,bars,data,names,origin in cases():
        flags=choices(plan,data,names,origin)
        for mode in MARKETS[:2]:
            executor=None
            if label in ("full","recent"):
                executor=engine("stress" if mode.label=="thin" else "original",params,{},trend,[])
            for rule in RULES:
                decisions={}
                def allow(t,kind,last):
                    decision=qualify(rule,flags,t,last)
                    decisions[utc(t)[:10]]=(decision,*map(int,flags[t]))
                    return bool(decision)
                stats,log=evaluate(plan,trend,bars,mode,left,right=right,
                                   size_rule=sizing("half_evening",set()),allow_extra=allow,
                                   base_executor=executor,extra_executor=executor)
                if stats[9] or stats[10]:
                    raise ValueError("Incomplete liquidation")
                weeks=list(attribution(log,left,right))
                wins=sum(w[6]>0 for w in weeks)
                extra=[r for r in log if r[1] and r[5]>0]
                early=[r[-1] for r in extra if decisions[r[0]][0]=="early"]
                pnl=math.fsum(r[-1] for r in extra)
                if rule=="original":
                    ref=refs[label,mode.label]
                    if (not math.isclose(stats[3],float(ref["net"]),abs_tol=1e-10)
                            or not math.isclose(pnl,float(ref["pnl"]),abs_tol=1e-8)
                            or wins!=int(ref["wins"]) or early):
                        raise ValueError("Account 20 mismatch")
                key=[label,mode.label,rule]
                rows.append([*key,stats[3],stats[4] if label in ("full","recent") else "",stats[5],
                             len(weeks),sum(w[1]!="idle" for w in weeks),wins,
                             sum(g[2]>168 for g in gaps(log)),len(extra),pnl,len(early),
                             sum(x>0 for x in early),math.fsum(early),math.fsum(sorted(early)[:-3])])
                for r in log:
                    info=decisions[r[0]] if r[1] else ("main","","")
                    trades.append([*key,*info,*r])
        print(label,flush=True)
    OUT.mkdir(exist_ok=True,parents=True)
    save_csv(OUT/"summary.csv","period market rule net cagr dd weeks active wins gaps entries pnl "
             "early early_wins early_pnl early_ex3",rows)
    save_csv(OUT/"trades.csv","period market rule timing drop buyers day extra pair entry sale paid reason unsold pnl",trades)


if __name__=="__main__":
    run()
