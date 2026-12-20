"""Recompute account cash, liquidity sizing and stop history for each 12-month start."""
from statistics import median

from exits import MARKETS
from market import utc
from recovery import starts
from regime_test import FIRST,LAST
from report import save_csv
from risk_replay import FIELDS,replay
from rotation import OUT,generate
from rotation_data import panel
from rotation_run import load,split


def run():
    a=panel()
    full=generate(a)
    modes={k:full[k] for k in ("main","trades")}
    modes["fixed_reversal"]=split(full["trades"],full["main"])
    bars=load(modes,a,False)
    results=[]
    summary=[]
    for market in MARKETS[:2]:
        for rule,(orders,trend) in modes.items():
            book=[(t,[(o,bars[o.pair,t]) for o in group]) for t,group in orders.items()]
            series=[]
            for left,right in starts(FIRST,LAST):
                stats,*_=replay(book,trend,"stopped",market,left,right)
                results.append([rule,market.label,utc(left)[:10],utc(right)[:10],*stats])
                series.append(stats)
            if rule=="main":
                ref=series
            net=[x[2] for x in series]
            row=[rule,market.label,len(net),sum(x>0 for x in net),min(net),median(net),
                 max(x[4] for x in series),sum(x[2]>=.30 and x[4]<=.20 for x in series),
                 sum(x[2]>y[2]+1e-10 for x,y in zip(series,ref,strict=True)),
                 sum(x[4]<y[4]-1e-10 for x,y in zip(series,ref,strict=True))]
            summary.append(row)
            print(*row[:4],*(f"{x:.2%}" for x in row[4:7]),*row[7:],flush=True)
    save_csv(OUT/"windows.csv","rule market start end_exclusive "+FIELDS,results)
    save_csv(OUT/"rolling.csv","rule market windows positive worst median deepest target higher lower_dd",summary)


if __name__=="__main__":
    run()
