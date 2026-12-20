"""Separate effects of sizing by prior volume and pricing by the current book."""
from collections import defaultdict
import csv
from itertools import groupby
import math
from audit import OUT
from engine import CAPITAL
from liquidity import VOLUME_SHARE
from market import STEP, utc
from minute_audit import execute, quote, timestamp
from report import save_csv
from reversal import Plan
from spot_archive import read_month


def evaluate(folder):
    with (folder/"trades.csv").open(encoding="utf-8") as f:
        trades = list(csv.DictReader(f))
    needed = defaultdict(set)
    for r in trades:
        t = timestamp(r["entry_utc"])-STEP
        needed[r["pair"][:-4],utc(t)[:7]].add(t)
    volume = {}
    for (a,m),times in needed.items():
        by_time = {}
        read_month(a,m,turnover=by_time)
        volume.update({(a,t):by_time[a,t] for t in times})
    equity = peak = CAPITAL
    dd = 0.
    daily = []
    skipped = reduced = 0
    plan = Plan()
    output = []
    for day,group in groupby(trades,key=lambda r:r["entry_utc"][:10]):
        batch = list(group)
        weight = min(plan.per_asset,plan.cap/len(batch))
        before = equity
        for r in batch:
            a = r["pair"][:-4]
            t = timestamp(r["entry_utc"])
            limit = volume[a,t-STEP]/15*VOLUME_SHARE
            budget = min(weight*before,limit*plan.costs.buy)
            if budget/plan.costs.buy < 10:
                skipped += 1
                continue
            if budget < weight*before:
                reduced += 1
            bars = quote((r["pair"],t,False))
            buy,sell,j = execute(bars,0)
            pnl = budget*(sell*plan.costs.sell/(buy*plan.costs.buy)-1)
            equity += pnl
            output.append([a,utc(t),volume[a,t-STEP],budget,pnl])
        peak = max(peak,equity)
        dd = max(dd,1-equity/peak)
        daily.append(equity/before-1)
    ex3 = math.prod(1+x for x in sorted(daily)[:-3])-1
    print(folder,f"volume-only {equity/CAPITAL-1:+.2%}, day DD {dd:.2%}, ex3 {ex3:+.2%}, reduced {reduced}, skipped {skipped}")
    save_csv(folder/"volume.csv","asset entry_utc previous_15m_turnover basis pnl",output)


if __name__=="__main__":
    for name in ("research","earlier","control"):
        evaluate(OUT/name)
