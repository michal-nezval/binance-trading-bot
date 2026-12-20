"""Replay the exact same reversal account used for paper trading."""
import math
import random
from dataclasses import replace
from pathlib import Path

from engine import CAPITAL, Costs
from market import STEP, utc
from report import save_csv
from reversal import Portfolio, Plan
from spot_archive import ASSETS, CONTROL, DAY, HALTS, months, read_month

OUT = Path("reports/reversal")
BASE = Plan()
SCENARIOS = {
    "base": BASE,
    "double": replace(BASE, costs=Costs(.002,.001)),
    "stress": replace(BASE, costs=Costs(.001,.005)),
    "immediate": replace(BASE, wait=0),
    "late": replace(BASE, wait=2),
    "shallower": replace(BASE, drop=.072, four_hour=.09),
    "deeper": replace(BASE, drop=.088, four_hour=.11),
    "wick_v1": replace(BASE, wick=True, drop=.06),
}


def replay(start, end, assets):
    portfolios = {name: Portfolio(plan, assets=assets) for name,plan in SCENARIOS.items()}
    daily = {name: [] for name in portfolios}
    for month in months(start,end):
        rows = [read_month(a,month) for a in assets]
        for bars in zip(*rows,strict=True):
            t = bars[0].t
            prices = dict(zip(assets,bars))
            for name,p in portfolios.items():
                if t-DAY in HALTS:
                    p.skip_halt(t-DAY)
                p.step(prices)
                if (t+STEP)%DAY == 0:
                    daily[name].append((t+STEP-DAY, p.cash))
        for p in portfolios.values():
            p.reconcile()
    return portfolios,daily


def ledger(trades):
    for x in trades:
        p = x.position
        yield [p.asset+"USDT",utc(p.signal),utc(p.entry),utc(x.exit),p.buy,x.sell,p.qty,
               p.basis,x.fees,x.pnl,x.reason]


HEADER = "pair signal_bar_utc entry_utc exit_bar_utc buy sell qty basis fees pnl reason"


def audit(start, end, folder, assets=ASSETS):
    portfolios,daily = replay(start,end,assets)
    folder.mkdir(parents=True,exist_ok=True)
    save_csv(folder/"trades.csv",HEADER,ledger(portfolios["base"].trades))
    save_csv(folder/"daily.csv","day_utc "+" ".join(portfolios),
             ([utc(t)[:10]]+[days[i][1] for days in daily.values()]
              for i,(t,_) in enumerate(daily["base"])))
    rows = []
    print(start,end,"   return   DD    low_DD  ex3  trades days")
    for name,p in portfolios.items():
        changes = [v/(daily[name][i-1][1] if i else CAPITAL)-1
                   for i,(_,v) in enumerate(daily[name])]
        ex3 = math.prod(1+x for x in sorted(changes)[:-3])-1
        stats = [p.cash/CAPITAL-1,p.dd,p.low_dd,ex3]
        counts = [len(p.trades),sum(x!=0 for x in changes)]
        print(f"{name:10}",*(f"{x:7.2%}" for x in stats),*counts,flush=True)
        rows.append([name,*stats,*counts])
    save_csv(folder/"summary.csv","scenario return dd low_dd ex3 trades active_days",rows)
    last = previous = CAPITAL
    factors = {}
    for i,(t,v) in enumerate(daily["base"]):
        key = utc(t)[:7]
        factors[key] = factors.get(key, 1) * (v/previous)
        previous = v
        if i+1 == len(daily["base"]) or utc(t+DAY)[5:10]=="01-01":
            print(utc(t)[:4],f"{v/last-1:+.2%}")
            last = v
    rng = random.Random(101)
    values = list(factors.values())
    samples = sorted(math.prod(rng.choices(values,k=len(values)))-1 for _ in range(10000))
    print("Monthly bootstrap 2.5%,97.5%",f"{samples[250]:+.2%}",f"{samples[9749]:+.2%}")
    save_csv(folder/"monthly.csv","month return",[(k,v-1) for k,v in factors.items()])


if __name__ == "__main__":
    audit("2021-01","2022-01",OUT/"earlier")
    audit("2022-01","2026-12",OUT/"research")
    audit("2022-01","2026-12",OUT/"control",CONTROL)
