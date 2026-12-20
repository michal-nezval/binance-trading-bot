"""Use only closed candles to decide whether to take the midnight trade early."""
import csv
import math
from statistics import fmean

import numpy as np

from book_stress import profile,engine
from daily_policy import SYMBOLS
from daily_switch import evaluate
from exits import MARKETS
from market import STEP,stamp
from midnight_choice import OUT as REF,summarize
from midnight_profit import cases
from prior_size import sizing
from report import save_csv
from spot_archive import ASSETS,DAY

OUT=REF.parent/"confirmation"
RULES=("original","daily","third","bounce","demand","absorption","breadth","recovery")


def observe(closed,symbol):
    """Last 4h before ranking and the completed waiting quarter. No execution candle."""
    if (closed.shape!=(6,len(ASSETS),18) or not np.isfinite(closed).all() or
            np.min(closed[:4])<=0 or np.min(closed[4:])<0 or (closed[5]>closed[4]).any()):
        raise ValueError("Invalid completed candles")
    close=closed[3]
    returns=close[:,-2]/close[:,0]-1
    j=ASSETS.index(symbol)
    if symbol!=min(SYMBOLS,key=lambda a:returns[ASSETS.index(a)]):
        raise ValueError("Ranking does not match the midnight signal")
    change=close[:,-1]/close[:,-2]-1
    volume,buy=closed[4:,j,-1]
    share=float(buy/volume) if volume else None
    breadth=int(np.sum(change>0))
    move=float(returns[j])
    up=change[j]>0
    drop=move<0
    signals=dict(bounce=drop and up,demand=drop and up and share is not None and share>.5,
                 absorption=drop and up and share is not None and share<.5,
                 breadth=drop and up and breadth>len(ASSETS)//2,
                 recovery=drop and change[j]>.003)
    return [move,float(change[j]),share,breadth],{k for k,v in signals.items() if v}


def observations(plan,data,names,origin):
    indices=[names.index(a) for a in ASSETS]
    for group in plan:
        for t,b,p in group:
            if not p:
                continue
            o,=b
            k=(t-origin)//STEP
            if t%DAY!=STEP or k<18 or (t-origin)%STEP or o.time!=t or p.name!="extra":
                raise ValueError("Unexpected supplemental order")
            yield t,observe(data[:6,indices,k-18:k],o.pair[:-4])


def allow(rule,flags):
    if rule not in RULES:
        raise ValueError("Unknown rule")
    def accept(t,kind,last):
        if kind!="extra" or t%DAY!=STEP or last is not None and last>=t:
            raise ValueError("Invalid midnight calendar")
        if last is None:
            return True
        age=t//DAY-last//DAY
        return age>=6 or rule=="daily" or (age>=3 and (rule=="third" or rule in flags[t][1]))
    return accept


def breakdown(log,flags):
    for d,extra,pair,entry,sale,paid,reason,remaining,pnl in log:
        if not extra or not paid:
            continue
        if remaining or sale[:10]!=d:
            raise ValueError("Unsettled order")
        t=stamp(d)+STEP
        features,labels=flags[t]
        yield [d,pair,entry,sale,paid,pnl,pnl/paid,reason,*features,*[int(k in labels) for k in RULES[3:]]]


def totals(rows):
    pnl=[r[5] for r in rows]
    return [len(rows),sum(x>0 for x in pnl),math.fsum(r[4] for r in rows),math.fsum(pnl),
            math.fsum(x for x in pnl if x>0),math.fsum(x for x in pnl if x<0),
            fmean(r[6] for r in rows) if rows else None,min(pnl,default=None),
            math.fsum(sorted(pnl)[:-3]) if len(rows)>3 else None]


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    with (REF/"summary.csv").open(encoding="utf-8") as file:
        refs={(r["period"],r["market"]):r for r in csv.DictReader(file) if r["rule"]=="original"}
    params=profile()
    summary,ledger,by_year,conditional=[],[],[],[]
    for label,left,right,plan,trend,bars,data,names,origin in cases():
        flags=dict(observations(plan,data,names,origin))
        print(label,len(flags),flush=True)
        for mode in MARKETS[:2]:
            book="stress" if mode.label=="thin" and label in ("full","recent") else "original"
            executor=engine(book,params,{},trend,[])
            for rule in RULES:
                stats,log=evaluate(plan,trend,bars,mode,left,right=right,
                                   size_rule=sizing("half_evening",set()),allow_extra=allow(rule,flags),
                                   base_executor=executor,extra_executor=executor)
                result=summarize(stats,log,left,right)
                primary=[(r[0],r[2],r[3]) for r in log if not r[1]]
                if rule=="original":
                    ref=refs[label,mode.label]
                    for i,k in ((0,"net"),(2,"dd"),(3,"extra_net"),(5,"wins"),(7,"entries"),(11,"pnl")):
                        if not math.isclose(result[i],float(ref[k]),abs_tol=1e-8):
                            raise ValueError("Different account 20 "+k)
                    baseline=primary
                if primary!=baseline:
                    raise ValueError("Changed primary schedule")
                prefix=[label,mode.label,rule]
                summary.append([*prefix,*result])
                ledger.extend([*prefix,*r] for r in log)
                rows=list(breakdown(log,flags))
                if len(rows)!=result[7] or not math.isclose(math.fsum(r[5] for r in rows),result[11],abs_tol=1e-9):
                    raise ValueError("Incorrect supplemental ledger")
                if rule=="daily":
                    conditional.extend([label,mode.label,*r] for r in rows)
                for year in ["all",*sorted({r[0][:4] for r in rows})]:
                    subset=[r for r in rows if year=="all" or r[0][:4]==year]
                    by_year.append([*prefix,year,"all",*totals(subset)])
                    if rule=="daily":
                        for j,feature in enumerate(RULES[3:],12):
                            for value in (0,1):
                                by_year.append([*prefix,year,feature+str(value),
                                                *totals([r for r in subset if r[j]==value])])
                print(*prefix,result[5],result[7],round(result[11],2),flush=True)
    save_csv(OUT/"summary.csv","period market rule net cagr dd extra_net weeks wins idle entries days "
             "winning_days paid pnl per100 worst_usdt gaps",summary)
    save_csv(OUT/"trades.csv","period market rule day extra pair entry sale paid reason unsold pnl",ledger)
    save_csv(OUT/"by_year.csv","period market rule year selection n wins paid pnl gains losses mean_rate "
             "worst_usdt ex3",by_year)
    save_csv(OUT/"daily.csv","period market day pair entry sale paid pnl rate reason four change taker breadth_count "
             +" ".join(RULES[3:]),conditional)


if __name__=="__main__":
    run()
