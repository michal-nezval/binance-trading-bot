"""Reset cash and stop history at the start of each overlapping twelve-month period."""
from statistics import median

from exits import MARKETS
from market import utc
from recovery import starts
from regime_test import FIRST,LAST
from report import save_csv
from risk_replay import FIELDS
from rotation_data import panel
from rotation_run import load
from strength_plan import generate,OUT
from strength_replay import simulate


def run():
    data=panel()
    books={k:v for k,v in generate(data).items() if k[0]=="main" and k[1] in ("fixed","both")}
    bars=load(books,data,False)
    rows,summary=[],[]
    for market in MARKETS[:2]:
        for (_,rule),(orders,trend) in books.items():
            net=[]
            dd=[]
            for left,right in starts(FIRST,LAST):
                stats,*_=simulate(orders,trend,bars,market,("window",left,right))
                rows.append([rule,market.label,utc(left)[:10],utc(right)[:10],*stats])
                net.append(stats[2])
                dd.append(stats[4])
            if rule=="fixed":
                ref=net
            summary.append([rule,market.label,len(net),sum(x>0 for x in net),min(net),median(net),
                            max(dd),sum(x>=.3 and y<=.2 for x,y in zip(net,dd,strict=True)),
                            sum(x>y+1e-10 for x,y in zip(net,ref,strict=True))])
            print(*summary[-1],flush=True)
    save_csv(OUT/"windows.csv","rule market start end_exclusive "+FIELDS,rows)
    save_csv(OUT/"rolling.csv","rule market periods positive worst median deepest target higher",summary)


if __name__=="__main__":
    run()
