"""Replay all nine fixed index signals on historical spot minutes, with daily fills and costs."""
import argparse
import math

from daily_frequency import window
from daily_target import attribution,metrics
from exits import Exit,MARKETS
from premium_signal import OUT,plans,premium_panel
from regime_test import FIRST,LAST,SPLIT
from report import save_csv
from risk_replay import replay
from rotation_data import panel


def load(data,cases):
    unique={(o.pair,o.time):o for orders in cases.values() for o in orders}
    bars={}
    for pair,t in sorted(unique,key=lambda k:k[1]):
        o=unique[pair,t]
        # All signals start selling after 3.5h or at 23:15, whichever comes first.
        b=window(o,data)
        bars[pair,t]=b[:241].copy()
        if not math.isclose(o.open,b[0,0],rel_tol=1e-8) and b[0,6]>0:
            raise ValueError("Quarter and minute opens differ")
    print("Verified",len(bars),"distinct execution windows",flush=True)
    return bars


def run(scaled=False):
    data=panel()
    cases=plans(data,premium_panel(),scaled=scaled)
    bars=load(data,cases)
    rows,trades,years=[],[],[]
    for (rule,n),orders in cases.items():
        book=[(o.time,[(o,bars[o.pair,o.time])]) for o in orders]
        for market in MARKETS[:2]:
            for label,start,stop in (("early",FIRST,SPLIT),("recent",SPLIT,LAST),("full",FIRST,LAST)):
                stats,days,_,log=replay(book,{},"stopped",market,start,stop,reversal=Exit("time",lead=30))
                wins,losses,net,*_=metrics(days)
                if not math.isclose(stats[2],net,abs_tol=1e-10):
                    raise ValueError("Unreconciled day")
                rows.append([rule,n,market.label,label,len(days),wins,losses,net,*stats[3:7],
                             *attribution(log,market)])
                if label=="full":
                    trades.extend([rule,n,market.label,r[0],r[1],r[2],r[5],r[7],r[8],r[9],
                                   days[r[1][:10]]] for r in log)
                    for y in range(2022,2027):
                        sample={d:g for d,g in days.items() if d.startswith(str(y))}
                        years.append([rule,n,market.label,y,*metrics(sample)[:3]])
                if market.label=="normal":
                    print(rule,n,label,stats[0],wins,f"{net:+.2%}",f"ex3 {stats[5]:+.2%}",stats[6],flush=True)
    folder=OUT/"scaled" if scaled else OUT
    unit="threshold_scale" if scaled else "threshold_bp"
    save_csv(folder/"summary.csv","rule "+unit+" market period signals wins losses net cagr dd ex3 unfinished "
             "filled turnover gross fees slip pnl break_even_per_side",rows)
    save_csv(folder/"trades.csv","rule "+unit+" market pair entry_utc last_sale_utc paid reason residual pnl net",trades)
    save_csv(folder/"years.csv","rule "+unit+" market year wins losses net",years)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--scaled",action="store_true")
    run(parser.parse_args().scaled)
