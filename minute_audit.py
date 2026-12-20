"""Audit filled reversal-v2 trades against finer public spot bars, without changing signals."""
import argparse
import csv
import json
import math
from concurrent.futures import ThreadPoolExecutor
from itertools import groupby
from pathlib import Path

import market
from audit import BASE, OUT
from engine import CAPITAL, Costs
from market import STEP, stamp, utc
from report import atomic, save_csv
from spot_archive import ASSETS, CONTROL, HOLDOUT, DAY

MINUTE = 60_000
CACHE = Path("data/minute")


def timestamp(label):
    day, hm = label.split()
    hour, minute = map(int,hm.split(":"))
    return stamp(day) + (hour*60+minute)*MINUTE


def deadline(start):
    return min(start+BASE.hold*STEP, (start//DAY+1)*DAY-STEP)


def validate(rows, start):
    expected = (deadline(start)-start)//MINUTE+1
    if len(rows) != expected:
        raise ValueError(f"{utc(start)}: {len(rows)} bars, expected {expected}")
    result = []
    for i,r in enumerate(rows):
        if r[0] != start+i*MINUTE or r[6] != r[0]+MINUTE-1:
            raise ValueError(f"Bad timestamp at {r[0]}")
        o,h,l,c = map(float,r[1:5])
        if not (0 < l <= min(o,c) <= max(o,c) <= h < math.inf):
            raise ValueError(f"Bad prices at {r[0]}")
        result.append((o,h,l,c,float(r[7])))
    return result


def quote(job):
    symbol,start,online = job
    if symbol not in {x+"USDT" for x in ASSETS+CONTROL+HOLDOUT}:
        raise ValueError(symbol)
    path = CACHE/f"{symbol}-{start}.json"
    if not path.exists() and online:
        rows = market.get("klines",symbol=symbol,interval="1m",startTime=start,
                          endTime=deadline(start)+MINUTE-1,limit=250)
        validate(rows,start)
        atomic(path,json.dumps(rows))
    return validate(json.loads(path.read_text(encoding="utf-8")),start)


def execute(bars, delay):
    # For delayed tests also close one minute early to stay within the UTC session.
    buy = bars[delay][0]
    floor = buy*(1-BASE.stop)
    end = len(bars)-1-int(delay>0)
    if delay >= end:
        raise ValueError("Invalid delay")
    for j in range(delay,end):
        op,_,low = bars[j][:3]
        if low <= floor:
            return buy,min(op,floor),j
    return buy,bars[end][0],end


def evaluate(folder, online):
    with (folder/"trades.csv").open(encoding="utf-8") as file:
        trades = list(csv.DictReader(file))
    jobs = [(r["pair"],timestamp(r["entry_utc"]),online) for r in trades]
    with ThreadPoolExecutor(max_workers=4) as pool:
        series = list(pool.map(quote,jobs))
    # Prices at scheduled opens must match the independent monthly archive.
    for r,bars in zip(trades,series):
        if not math.isclose(float(r["buy"]),bars[0][0]*(1+BASE.costs.slip),rel_tol=1e-8):
            raise ValueError("Entry mismatch: "+str(r))
    print(folder, "matched",len(trades),"entries",flush=True)
    rows = []
    for delay,slip in [(0,.0005),(1,.0005),(5,.0005),(1,.002),(1,.005)]:
        costs = Costs(BASE.costs.fee,slip)
        equity = peak = CAPITAL
        dd = 0
        returns = []
        stressed = []
        gap_stops = 0
        participation = []
        for date, grouped in groupby(zip(trades,series),key=lambda p:p[0]["entry_utc"][:10]):
            batch = list(grouped)
            weight = min(BASE.per_asset,BASE.cap/len(batch))
            change = haircut = 0.
            for trade,bars in batch:
                buy,sell,j = execute(bars,delay)
                if sell < buy*(1-BASE.stop):
                    gap_stops += 1
                qty = weight*equity/(buy*costs.buy)
                entry_share = qty*buy/bars[delay][4] if bars[delay][4] else math.inf
                exit_share = qty*sell/bars[j][4] if bars[j][4] else math.inf
                participation.append(max(entry_share,exit_share))
                contribution = weight*(sell*costs.sell/(buy*costs.buy)-1)
                change += contribution
                # Ex-post sensitivity only. Give no credit to profitable high-volume
                # participation trades, but keep their losses and all trading costs.
                haircut += (min(contribution, weight*(costs.sell/costs.buy-1))
                            if participation[-1] > .05 else contribution)
            returns.append(change)
            stressed.append(haircut)
            equity *= 1+change
            peak = max(peak,equity)
            dd = max(dd,1-equity/peak)
        ex3=math.prod(1+x for x in sorted(returns)[:-3])-1
        print(f"delay {delay}m slip {slip:.2%} total {equity/CAPITAL-1:+.2%} end-day DD {dd:.2%} ex3 {ex3:+.2%} gap stops {gap_stops} max participation {max(participation):.3%}",flush=True)
        rows.append([delay,slip,equity/CAPITAL-1,dd,ex3,gap_stops,max(participation),
                     sum(x>.05 for x in participation),math.prod(1+x for x in stressed)-1])
    save_csv(folder/"minute.csv","entry_delay_min slip return close_dd ex3 gap_stops max_volume_share over5pct haircut",rows)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--download",action="store_true")
    args = p.parse_args()
    CACHE.mkdir(parents=True,exist_ok=True)
    for name in ("research","earlier","control"):
        evaluate(OUT/name,args.download)
