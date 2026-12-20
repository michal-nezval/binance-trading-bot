"""Vary only the starting balance. Preserve fixed spot volumes and order minima."""
import math
from blind import (ASSETS, BLIND, OUT, WARM, END, FIRST, LAST, MARKETS,
                   plans, load, load_assets, history, replay, save_csv)
from blind_audit import REFERENCE, read
from engine import CAPITAL
from technical_test import minute_bars


def run():
    rows=[]
    main=history("main")
    for label,assets,ref in (("main",ASSETS,REFERENCE/"minute.csv"),("blind",BLIND,OUT/"summary.csv")):
        a=main if label=="main" else load_assets(assets,WARM,END)
        planned,trend=plans(a,assets,main[3,0])
        orders=planned["favor"]
        bars=load(a,orders,False) if label=="blind" else {
            (o.pair,t):minute_bars(o) for t,g in orders.items() for o in g}
        book=[(t,[(o,bars[o.pair,t]) for o in group]) for t,group in orders.items()]
        check={r["market"]:r for r in read(ref) if r["period"]=="full" and r["rule"]=="favor"}
        for market in MARKETS[:2]:
            for capital in (1000.,CAPITAL,50000.):
                stats,_,_,trades=replay(book,trend,"stopped",market,FIRST,LAST,capital=capital)
                if capital==CAPITAL:
                    for i,k in ((2,"net"),(3,"cagr"),(4,"minute_dd")):
                        if not math.isclose(stats[i],float(check[market.label][k]),abs_tol=1e-10):
                            raise ValueError("Scale test does not reproduce original")
                paid=math.fsum(r[5] for r in trades)
                rows.append([label,market.label,capital,*stats[:7],paid,capital*stats[2]])
                print(label,market.label,int(capital),*(f"{v:+.2%}" for v in stats[3:5]),stats[6],flush=True)
    save_csv(OUT/"capital.csv","panel market capital trades days net cagr minute_dd ex3 unfinished "
             "total_purchases net_usdt",rows)


if __name__=="__main__":
    run()
