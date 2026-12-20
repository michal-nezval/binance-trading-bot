"""Replay monthly rotations against the fixed account, including all switching dates."""
import argparse
import csv
import math
from pathlib import Path

import blind
import early
from breadth import PERIODS
from exits import MARKETS,SERIES
from market import STEP,utc
from minute_spot import DEV,CHECK
from regime_test import FIRST,LAST,ORIGIN
from report import save_csv
from risk_replay import FIELDS,replay
from rotation import OUT,generate
from rotation_data import panel,POOL
from rsi_split import compare
from spot_archive import DAY
from technical_test import minute_bars

SOURCE=dict(assets=POOL,start=FIRST,end=LAST,root=blind.ROOT)


def load(books,data,download):
    unique={(o.pair,t):o for book,_ in books.values() for t,batch in book.items() for o in batch}
    extra={k:o for k,o in unique.items() if o.pair[:-4] not in DEV+CHECK and
           not (SERIES/f"{o.pair}-{o.time}.json").exists()}
    if download:
        blind.ROOT.mkdir(exist_ok=True,parents=True)
        early.download([("extra",list(extra.values()))],**SOURCE)
    bars={}
    for (pair,t),o in sorted(unique.items(),key=lambda item:item[0][1]):
        day=t//DAY*DAY
        if (pair,t) in extra:
            window=blind.daily_window(o,early.archive((pair,day,False),**SOURCE))
        else:
            window=minute_bars(o)
        begin,end=(t-ORIGIN)//STEP,(day+DAY-STEP-ORIGIN)//STEP
        try:
            blind.reconcile(window,data[:6,POOL.index(pair[:-4]),begin:end])
        except ValueError as exc:
            raise ValueError(f"{pair} {utc(t)} {exc}") from exc
        bars[pair,t]=window
    print("Verified",len(bars),"distinct minute windows",flush=True)
    return bars


def split(trending,falling):
    a,trend=trending
    b,other=falling
    if set(trend)!=set(other):
        raise ValueError("Mismatched growth schedules")
    # Both universes share the same BTC regime and midnight trend schedule.
    # No later intraday result or reversal enters the choice.
    scheduled={t//DAY for t in trend}
    book={t:group for t,group in b.items() if t//DAY not in scheduled}
    book.update({t:a[t] for t in trend})
    return dict(sorted(book.items())),trend


def evaluate(books,bars):
    books=dict(books)
    books["fixed_trend"]=split(books["main"],books["trades"])
    books["fixed_reversal"]=split(books["trades"],books["main"])
    summaries,ledger,daily,annual=[],[],{},[]
    for rule,(orders,trend) in books.items():
        if rule in ("main","top"):
            with Path(f"reports/shape/{rule}/focus/minute.csv").open(encoding="utf-8") as file:
                check={(r["market"],r["period"]):r for r in csv.DictReader(file) if r["rule"]=="favor"}
        book=[(t,[(o,bars[o.pair,t]) for o in batch]) for t,batch in orders.items()]
        for market in MARKETS:
            for period,left,right in PERIODS:
                stats,days,decisions,trades=replay(book,trend,"stopped",market,left,right)
                if rule in ("main","top") and any(
                        not math.isclose(float(check[market.label,period][field]),v,abs_tol=1e-10)
                        for field,v in zip(FIELDS.split(),stats)):
                    raise ValueError("Reference mismatch")
                summaries.append([rule,market.label,period,*stats])
                if period=="full":
                    daily["available" if rule=="main" else rule,market.label]=days
                    ledger.extend([rule,market.label,*d,*r[1:]]
                                  for d,r in zip(decisions,trades,strict=True))
                    print(rule,market.label,stats[0],*(f"{v:+.2%}" for v in stats[3:6]),
                          "unfinished",stats[6],flush=True)
                    for year in range(2022,2027):
                        net=math.prod(1+x for d,x in days.items() if d.startswith(str(year)))-1
                        annual.append([rule,market.label,year,net])
                    if not math.isclose(math.prod(1+x[-1] for x in annual[-5:])-1,stats[2],abs_tol=1e-9):
                        raise ValueError("Daily ledger does not reconcile")
    save_csv(OUT/"summary.csv","rule market period "+FIELDS,summaries)
    save_csv(OUT/"trades.csv","rule market planned_utc pair trend weight after_stop entry_utc last_minute_utc "
             "qty buy_vwap basis proceeds reason residual pnl",ledger)
    save_csv(OUT/"years.csv","rule market year net",annual)
    save_csv(OUT/"paired.csv","rule market difference p05 p95 difference_ex3 cagr_p05 cagr_p95 removed_days",
             compare(PERIODS,daily,tuple(books)[1:]))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--download",action="store_true")
    args=parser.parse_args()
    data=panel()
    books=generate(data)
    evaluate(books,load(books,data,args.download))
