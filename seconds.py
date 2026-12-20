"""Short public spot windows around planned fills. No keys or trading endpoints."""
import argparse
import json
import math
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

import market
from report import atomic
from regime_minute import orders
from spot_archive import ASSETS
from universe import OUT

ROOT=Path("data/seconds")
COUNT=180
SECOND=1000


def decode(order,raw):
    if not isinstance(raw,list) or len(raw)!=COUNT:
        raise ValueError(f"{order.pair} {market.utc(order.time)}: incomplete second bars")
    data=[]
    for i,r in enumerate(raw):
        t=order.time+i*SECOND
        if not isinstance(r,list) or len(r)<11 or int(r[0])!=t or int(r[6])!=t+SECOND-1:
            raise ValueError("Second boundary mismatch")
        op,hi,lo,close,base=map(float,r[1:6])
        quote,buy=float(r[7]),float(r[10])
        if not (0<lo<=min(op,close)<=max(op,close)<=hi<math.inf and
                0<=buy<=quote<math.inf and 0<=base<math.inf and bool(base)==bool(quote)):
            raise ValueError(f"Bad second price or volume at {t}")
        vwap=quote/base if base else op
        if not lo*.9999<=vwap<=hi*1.0001:
            raise ValueError(f"Bad second VWAP at {t}")
        data.append((op,hi,lo,close,quote,vwap,base,buy))
    return data


def load(order,online=False):
    if order.pair not in {a+"USDT" for a in ASSETS} or order.time%market.STEP:
        raise ValueError("Unexpected second query")
    path=ROOT/f"{order.pair}-{order.time}.json"
    if path.exists() or not online:
        return decode(order,json.loads(path.read_text(encoding="utf-8")))
    rows=market.get("klines",symbol=order.pair,interval="1s",limit=COUNT,
                    startTime=order.time,endTime=order.time+COUNT*SECOND-1)
    bars=decode(order,rows)
    atomic(path,json.dumps(rows,separators=(",",":")))
    return bars


def reconcile(seconds,minutes):
    """Zero-trade seconds can carry forward an earlier price. Only aggregate actual trades."""
    if len(seconds)!=COUNT or len(minutes)<COUNT//60:
        raise ValueError("Incomplete price alignment")
    for i,bar in enumerate(minutes[:COUNT//60]):
        window=seconds[i*60:(i+1)*60]
        active=[s for s in window if s[6]]
        if active:
            prices=(active[0][0],max(s[1] for s in active),min(s[2] for s in active),active[-1][3])
            if prices!=tuple(bar[:4]):
                raise ValueError(f"OHLC mismatch in minute {i}: {prices} vs {bar[:4]}")
        elif bar[6]:
            raise ValueError(f"No trading in minute {i}")
        for col in (4,6,7):
            value=math.fsum(s[col] for s in active)
            if not math.isclose(value,bar[col],rel_tol=1e-8,abs_tol=1e-6):
                raise ValueError(f"Turnover mismatch in minute {i}, col {col}: {value} vs {bar[col]}")


def download(entries):
    ROOT.mkdir(exist_ok=True,parents=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        # Bound the number of submitted requests on a service error.
        for i in range(0,len(entries),15):
            batch=entries[i:i+15]
            for _ in pool.map(lambda o:load(o,True),batch):
                pass
            print(i+len(batch),len(entries),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--download",action="store_true")
    p.add_argument("--sample",action="store_true")
    args=p.parse_args()
    entries=orders(OUT/"main"/"original.csv")
    if args.sample:
        entries=[entries[0],next(o for o in entries if market.utc(o.time).startswith("2025-10-10")),entries[-1]]
    if args.download:
        download(entries)
    else:
        print(sum(len(load(o)) for o in entries),"seconds")
