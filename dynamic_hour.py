"""Isolate the 60-minute review without substituting candle volumes for order books."""
import csv
import math
from dataclasses import replace

from book_stress import engine,profile
from exits import MARKETS
from midnight_risk import prepare,simulate
from regime_test import FIRST,SPLIT
from report import save_csv
from weekly_session import OUT as ROOT

OUT=ROOT/"dynamic"


def match(orders,executor):
    for groups,policy,mode,budget,capital,before in orders:
        _,(after,),_=executor(groups,replace(policy,review_loss=True),mode,budget=budget,capital=capital,record=None)
        if before[:2]!=after[:2] or before[3:6]!=after[3:6] or after[8]:
            raise ValueError("Different entry or incomplete liquidation")
        yield [before[1][:10],before[0],before[1],before[5],before[2],after[2],before[7],after[7],
               before[-1],after[-1],after[-1]-before[-1]]


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    with (ROOT/"summary.csv").open(encoding="utf-8") as file:
        refs={(r["market"],r["period"]):r for r in csv.DictReader(file) if r["slot"]=="0" and r["hold"]=="close"}
    plan,trend,bars=prepare()
    modified=[[(t,b,replace(p,review_loss=True) if p else None) for t,b,p in g] for g in plan]
    summary,paired,trades=[],[],[]
    params=profile()
    for mode in MARKETS[:2]:
        for label,left in (("full",FIRST),("recent",SPLIT)):
            executor=engine("stress" if mode.label=="thin" else "original",params,{},trend,[])
            orders=[]
            ref=refs[mode.label,label]
            key=[mode.label,label]
            for name,groups in (("account20",plan),("hour_only",modified)):
                stats,_,log=simulate(groups,trend,bars,mode,left,executor,orders if name=="account20" else None)
                if name=="account20":
                    if any(not math.isclose(stats[i],float(ref[col]),abs_tol=1e-10)
                           for i,col in enumerate(("cagr","dd","extra_net","weeks","wins","entries","profitable","stops"))):
                        raise ValueError("Account 20 mismatch")
                extra=math.fsum(r[-1] for r in log if r[1])
                summary.append([*key,name,*stats,extra,math.fsum(r[-1] for r in log)])
                trades.extend([*key,name,*r] for r in log)
                print(*key,name,stats[:2],stats[4:7],round(extra,2),flush=True)
            rows=list(match(orders,executor))
            if len(rows)!=int(ref["entries"]) or abs(math.fsum(r[-3] for r in rows)-summary[-2][-2])>1e-7:
                raise ValueError("Unmatched entries")
            paired.extend([*key,*r] for r in rows)
    save_csv(OUT/"hour.csv","market period variant cagr dd extra_net weeks wins entries profitable stops "
             "mean_loss tail_loss worst extra_pnl net_usdt",summary)
    save_csv(OUT/"paired.csv","market period day pair buy paid sale20 sale_hour reason20 reason_hour pnl20 pnl_hour delta",paired)
    save_csv(OUT/"trades.csv","market period variant day extra pair entry sale paid reason unsold pnl",trades)


if __name__=="__main__":
    run()
