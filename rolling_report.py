"""Pair every fresh 12-month run with BTC bought and sold on the same UTC boundaries."""
import csv
import json
import math
from itertools import chain
from pathlib import Path

import numpy as np

import early
from breadth import history
from engine import Costs
from exits import MARKETS
from market import STEP, stamp
from recovery import OUT, starts
from regime_test import ORIGIN, FIRST, LAST
from report import atomic, save_csv


def hold(panel,origin,left,right,slip):
    a,b=(left-origin)//STEP,(right-origin)//STEP
    if not 0<=a<b<=panel.shape[-1]:
        raise ValueError("Invalid benchmark range")
    open_price=panel[0,0,a]
    closes=panel[3,0,a:b]
    if not (0<open_price<math.inf and 0<closes[-1]<math.inf):
        raise ValueError("Unavailable BTC boundary price")
    costs=Costs(slip=slip)
    curve=np.r_[1.,closes[np.isfinite(closes)]/open_price*costs.sell/costs.buy]
    return curve[-1]-1,np.max(1-curve/np.maximum.accumulate(curve))


def build():
    rows=[]
    main=history("main")
    slips={m.label:m.slip for m in MARKETS}
    for name in ("main","top","early"):
        if name=="early":
            panel,origin,first,last=early.panel(),early.ORIGIN,early.START,early.END
        else:
            panel,origin,first,last=main,ORIGIN,FIRST,LAST
        windows=starts(first,last)
        seen=set()
        with (OUT/name/"windows.csv").open(encoding="utf-8") as file, \
                (OUT/"repeat"/name/"windows.csv").open(encoding="utf-8") as extra:
            for r in chain(csv.DictReader(file),csv.DictReader(extra)):
                market=r["market"]
                left,right=stamp(r["start_utc"]),stamp(r["end_exclusive_utc"])
                key=(market,r["exit"],left)
                if key in seen or (left,right) not in windows:
                    raise ValueError("Invalid or duplicate window")
                seen.add(key)
                btc,dd=hold(panel,origin,left,right,slips[market])
                rows.append([name,market,r["exit"],r["start_utc"],r["end_exclusive_utc"],
                             float(r["net"]),float(r["minute_dd"]),int(r["trades"]),float(r["ex3"]),
                             float(r["longest_days"]),int(r["recovered"]),btc,dd])
        if len(seen)!=10*len(windows):
            raise ValueError("Missing window")
    save_csv(OUT/"comparison.csv",
             "panel market exit start end_exclusive net minute_dd trades ex3 longest_days recovered btc btc_dd15m",rows)
    template=Path(__file__).with_name("rolling.html").read_text(encoding="utf-8")
    atomic(OUT/"index.html",template.replace("__ROWS__",json.dumps(rows,allow_nan=False)))
    for market in ("normal","thin"):
        part=[r for r in rows if r[:3]==["main",market,"unchanged"]]
        print(market,len(part),"beat BTC",sum(r[5]>r[11] for r in part),
              "profitable ex3",sum(r[8]>0 for r in part))


if __name__=="__main__":
    build()
