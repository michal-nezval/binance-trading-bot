"""Finer execution stress test for the frozen volume-surge trade ledger.

No signals use future data. Realized minute volume only determines the simulated
participation fill. A residual that cannot be liquidated is valued at zero.
"""
import csv
import json
import math
import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from itertools import groupby

from engine import CAPITAL
from flow import OUT
from minute_audit import BASE, CACHE, execute, timestamp, validate, quote
from report import save_csv


@dataclass(frozen=True)
class Stress:
    name: str
    seconds: int
    slip: float
    participation: float = 0
    reserve: int = 0
    adaptive: bool = False


SCENARIOS = (
    Stress("scheduled",0,.0005),
    Stress("one_minute",60,.0005),
    Stress("sliced",60,.0005,.02),
    Stress("sliced_expensive",60,.002,.02),
    Stress("thin",60,.002,.005),
    Stress("reserve",60,.0005,.02,25),
    Stress("reserve_expensive",60,.002,.02,25),
    Stress("reserve_thin",60,.002,.005,25),
    Stress("adaptive",60,.0005,.02,adaptive=True),
    Stress("adaptive_expensive",60,.002,.02,adaptive=True),
    Stress("adaptive_thin",60,.002,.005,adaptive=True),
)


def minute_data(trade):
    t = timestamp(trade["entry_utc"])
    rows = json.loads((CACHE/f"{trade['pair']}-{t}.json").read_text(encoding="utf-8"))
    candles = validate(rows,t)
    if not math.isclose(candles[0][0]*(1+BASE.costs.slip),float(trade["buy"]),rel_tol=1e-8):
        raise ValueError(f"Different entry: {trade}")
    bars = []
    for candle,r in zip(candles,rows):
        base,quote = float(r[5]),float(r[7])
        if not (0<=base<math.inf and 0<=quote<math.inf) or bool(base)!=bool(quote):
            raise ValueError("Invalid minute volume")
        vwap = quote/base if base else candle[0]
        if not candle[2]*.9999 <= vwap <= candle[1]*1.0001:
            raise ValueError("VWAP outside candle")
        bars.append((*candle,vwap,base))
    return bars


def slices(bars,budget,case,marks=None):
    """Five equal scheduled slices. A stop cancels pending buys and never loosens."""
    buy_cost = (1+case.slip)*(1+BASE.costs.fee)
    sell_cost = (1-case.slip)*(1-BASE.costs.fee)
    start = case.seconds//60
    deadline = len(bars)-1
    count = 5
    exit_start = deadline-count-case.reserve
    if start+count >= exit_start:
        raise ValueError("Insufficient intraday window")
    value = paid = inventory = target = 0.
    stopped = False
    exit_steps = 0
    for i in range(start,deadline):
        if case.adaptive and not exit_steps and inventory and i>=start+count:
            # Only completed minutes inform scheduling. Leave a safety margin
            # of two estimated liquidation windows, capped at half an hour.
            recent = bars[max(start,i-10):i]
            avg = math.fsum(x[-1] for x in recent)/len(recent)
            needed = math.ceil(inventory / (case.participation*avg)) if avg else 30
            if deadline-i <= min(30,count+2*needed):
                exit_steps = count
        op,_,low,close,_,vwap,volume = bars[i]
        capacity = case.participation*volume
        if not stopped and target and low <= target:
            stopped = True
        if not stopped and i < start+count:
            qty = min(budget/count/(vwap*buy_cost),capacity)
            paid += qty*vwap*buy_cost
            inventory += qty
            capacity -= qty
            if qty:
                target = max(target,paid/(inventory*buy_cost)*(1-BASE.stop))
                stopped = low <= target
        if stopped or i>=exit_start or exit_steps:
            steps = exit_steps or max(1,deadline-case.reserve-i)
            wanted = inventory if stopped else inventory/steps
            qty = min(wanted,capacity)
            price = min(op,target,vwap) if stopped else vwap
            value += qty*price*sell_cost
            inventory -= qty
            if exit_steps:
                exit_steps = max(1,exit_steps-1)
        if marks is not None:
            marks[i] += value-paid+inventory*close*sell_cost
        if (stopped or i>=exit_start or exit_steps) and inventory<=1e-12:
            if marks is not None:
                for k in range(i+1,deadline):
                    marks[k] += value-paid
            break
    if marks is not None:
        # A non-liquidated balance is also written off in the drawdown curve.
        marks[deadline] += value-paid
    return value-paid,paid,inventory>1e-12


def evaluate(folder, ledger="trades.csv"):
    with (folder/ledger).open(encoding="utf-8") as f:
        trades = list(csv.DictReader(f))
    groups = []
    initial = CAPITAL
    for day,group in groupby(trades,key=lambda r:r["entry_utc"][:10]):
        batch = list(group)
        groups.append((day,[(float(r["basis"])/initial,minute_data(r)) for r in batch]))
        initial += sum(float(r["pnl"]) for r in batch)
    summary = []
    marked = []
    for case in SCENARIOS:
        cash = peak = CAPITAL
        dd = fill = requested = residual = 0
        minute_peak, minute_dd = CAPITAL, 0.
        results = []
        for date,batch in groups:
            income = 0
            marks = [0.]*len(batch[0][1])
            for weight,bars in batch:
                if len(bars)!=len(marks):
                    raise ValueError("Inconsistent times within group")
                budget = cash*weight
                requested += budget
                if case.participation:
                    pnl,spent,unfinished = slices(bars,budget,case,marks)
                    residual += int(unfinished)
                else:
                    buy,sell,_ = execute(bars,case.seconds//60)
                    pnl = budget*(sell*BASE.costs.sell/(buy*BASE.costs.buy)-1)
                    spent = budget
                fill += spent
                income += pnl
            if case.participation:
                if not math.isclose(marks[-1],income,abs_tol=1e-8):
                    raise ValueError("Minute equity and cash disagree")
                for change in marks:
                    minute_peak = max(minute_peak,cash+change)
                    minute_dd = max(minute_dd,1-(cash+change)/minute_peak)
            results.append(income/cash)
            marked.append([date,case.name,income/cash,cash+income])
            cash += income
            peak = max(peak,cash)
            dd = max(dd,1-cash/peak)
        ex3=math.prod(1+x for x in sorted(results)[:-3])-1
        print(f"{folder.name:10} {case.name:17} net {cash/CAPITAL-1:+.2%} DD {dd:.2%} ex3 {ex3:+.2%} fill {fill/requested:.1%} residual {residual}")
        summary.append([case.name,cash/CAPITAL-1,dd,ex3,fill/requested,residual,
                        minute_dd if case.participation else None])
    prefix = "" if ledger=="trades.csv" else ledger.removesuffix(".csv")+"-"
    save_csv(folder/(prefix+"execution.csv"),"scenario return daily_dd ex3 fraction_filled residual_count minute_dd",summary)
    save_csv(folder/(prefix+"event_days.csv"),"day_utc scenario return equity",marked)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--download",action="store_true")
    parser.add_argument("--walkforward",action="store_true")
    args = parser.parse_args()
    if args.walkforward:
        panels = [(OUT.parent/"walkforward"/panel,ledger) for panel in ("main","control")
                  for ledger in ("volume.csv","peers.csv","reserve.csv","size35.csv","size50.csv",
                                 "size95.csv","cap50.csv","cap25.csv")]
    else:
        panels = [(OUT/panel,"trades.csv") for panel in ("research","recent","earlier","control","new")]
    if args.download:
        CACHE.mkdir(parents=True,exist_ok=True)
        jobs = set()
        for folder,ledger in panels:
            with (folder/ledger).open(encoding="utf-8") as file:
                jobs.update((r["pair"],timestamp(r["entry_utc"]),True) for r in csv.DictReader(file))
        with ThreadPoolExecutor(max_workers=4) as pool:
            for _ in pool.map(quote,jobs):
                pass
    for folder,ledger in panels:
        print(folder, ledger)
        evaluate(folder,ledger)
