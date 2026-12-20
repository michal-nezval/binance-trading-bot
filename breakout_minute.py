"""Replay confirmed weekly breaks alongside the RSI-sized paper strategy."""
import argparse
import csv
import math

from breakout import OUT
from exits import Exit, MARKETS, simulate
from recovery import OUT as REFERENCE
from regime_minute import orders, prepare_leaders
from report import save_csv
from rsi_size import groups
from rsi_split import compare, dataset
from spot_archive import DAY
from technicals import guarded_budget


def combine(base,extra):
    # The scan has already excluded midnight momentum and earlier reversals.
    # Preserve the original sizes for remaining simultaneous signals.
    book={t//DAY:(t,b) for t,b in base}
    for t,b in extra:
        day=t//DAY
        if day in book and book[day][0]<=t:
            raise ValueError("Breakout cannot replace an earlier order")
        book[day]=(t,b)
    return sorted(book.values())


def run(download):
    folder=OUT/"main"
    extra=prepare_leaders(orders(folder/"market_week.csv"),download)
    rows,bars,periods,overrides=dataset("main")
    base=list(groups("guarded",rows,bars))
    with (REFERENCE/"main"/"full.csv").open(encoding="utf-8") as file:
        check={(r["market"],r["period"]):r for r in csv.DictReader(file)
               if r["exit"]=="unchanged"}
    summary=[]
    daily={}
    for rule,book in (("available",base),("market_week",combine(base,extra))):
        for market in MARKETS:
            for period,left,right in periods:
                subset=[g for g in book if left<=g[0]<right]
                result,log,days=simulate(subset,Exit("time"),market,
                                         overrides=overrides,budget=guarded_budget)
                result[5]=(1+result[4])**(365.2425*DAY/(right-left))-1
                ref=check[market.label,period]
                if rule=="available" and not all(math.isclose(float(ref[k]),result[i],abs_tol=1e-10)
                        for i,k in ((4,"net"),(5,"cagr"),(6,"minute_dd"))):
                    raise ValueError("RSI reference mismatch")
                diff=result[5]-float(ref["cagr"])
                summary.append([rule,market.label,period,*result[2:],diff])
                if period=="full":
                    daily[rule,market.label]=days
                    print(rule,market.label,result[2],f"{result[5]:.2%} DD {result[6]:.2%} delta {diff:+.2%}")
                    if rule=="market_week" and market.label=="normal":
                        save_csv(folder/"trades.csv",
                                 "pair entry_utc last_minute_utc qty buy_vwap basis proceeds reason residual pnl",log)
    save_csv(folder/"minute.csv","rule market period trades days net cagr minute_dd ex3 unfinished added_cagr",summary)
    save_csv(folder/"paired.csv",
             "rule market difference p05 p95 difference_ex3 cagr_p05 cagr_p95 removed_days",
             compare(periods,daily,("market_week",)))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--download",action="store_true")
    run(parser.parse_args().download)
