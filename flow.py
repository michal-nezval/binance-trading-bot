"""Volume-filtered intraday signals with the same risk and exit rules as reversal-v2."""
import math
from collections import deque
from pathlib import Path

from audit import HEADER, ledger
from engine import CAPITAL, Costs
from market import STEP, utc
from report import save_csv
from reversal import Plan, Portfolio, VOLUME_SHARE
from spot_archive import ASSETS, CONTROL, DAY, HALTS, months, read_month

WINDOW = 96
MULTIPLE = 4.
OUT = Path("reports/flow")


class FlowPortfolio(Portfolio):
    def __init__(self, plan=Plan(), assets=ASSETS, threshold=MULTIPLE, require_buy=False):
        super().__init__(plan, assets=assets)
        self.threshold = threshold
        self.require_buy = require_buy
        self.past = deque(maxlen=WINDOW)
        self.totals = dict.fromkeys(assets,0.)
        self.relative = {}
        self.flow = {}

    def _hits(self, prices):
        return tuple(a for a in super()._hits(prices)
                     if (not self.threshold or self.relative.get(a,0) >= self.threshold)
                     and (not self.require_buy or self.flow[a][1] > .5*self.flow[a][0]))

    def allocation(self,asset,budget):
        # The candle that ends immediately before entry was observable before this fill.
        cap = self.past[-1][asset][0] / 15 * VOLUME_SHARE * self.plan.costs.buy
        return min(budget,cap) if min(budget,cap) >= 10*self.plan.costs.buy else 0.

    def advance(self,prices,flow,*,closed=True,enabled=True):
        if closed:
            if set(flow)!=set(self.assets) or not all(0<=b<=v<math.inf for v,b in flow.values()):
                raise ValueError("Chybí objem nebo je mimo rozsah.")
            self.flow = flow
            self.relative = {}
            if len(self.past)==WINDOW:
                for a in self.assets:
                    avg = self.totals[a]/WINDOW
                    if avg>0:
                        self.relative[a]=flow[a][0]/avg
        state = self.step(prices,closed=closed,enabled=enabled)
        if closed:
            for a in self.assets:
                self.totals[a] += flow[a][0] - (self.past[0][a][0] if len(self.past)==WINDOW else 0.)
            self.past.append(flow)
            if (self.last+STEP)%DAY==0:
                self.totals = {a:math.fsum(x[a][0] for x in self.past) for a in self.assets}
        return state

    def skip_halt(self,t):
        super().skip_halt(t)
        self.past.clear()
        self.totals = dict.fromkeys(self.assets,0.)


def current_signal(asset, raw):
    """Rebuild the most recent signal with exactly the same history as the audit."""
    portfolio = FlowPortfolio(assets=(asset,))
    if len(raw) != WINDOW+1:
        raise ValueError("Chybí historie objemů.")
    for i,(bar,total,buy) in enumerate(raw):
        state = portfolio.advance({asset:bar},{asset:(total,buy)},enabled=i==WINDOW)
    return portfolio.relative.get(asset), state.due


def replay(start,end,assets,folder):
    plans = {
        "price": FlowPortfolio(assets=assets,threshold=0),
        "flow": FlowPortfolio(assets=assets),
        "double": FlowPortfolio(Plan(costs=Costs(.002,.001)),assets),
        "buy": FlowPortfolio(assets=assets,threshold=0,require_buy=True),
        "late": FlowPortfolio(Plan(wait=2),assets),
    }
    daily = []
    for m in months(start,end):
        flow = {a:{} for a in assets}
        bars = [read_month(a,m,flow=flow[a]) for a in assets]
        for batch in zip(*bars,strict=True):
            t = batch[0].t
            prices = dict(zip(assets,batch))
            orders = {a:flow[a][t] for a in assets}
            for p in plans.values():
                if t-DAY in HALTS:
                    p.skip_halt(t-DAY)
                p.advance(prices,orders)
            if (t+STEP)%DAY==0:
                daily.append([utc(t)[:10]]+[p.cash for p in plans.values()])
        for p in plans.values():
            p.reconcile()
    rows = []
    for j,(name,p) in enumerate(plans.items(),1):
        returns = [row[j]/(daily[i-1][j] if i else CAPITAL)-1 for i,row in enumerate(daily)]
        ex3 = math.prod(1+x for x in sorted(returns)[:-3])-1
        rows.append([name,p.cash/CAPITAL-1,p.dd,ex3,len(p.trades),sum(x!=0 for x in returns)])
        print(folder.name,name,f"net {p.cash/CAPITAL-1:+.2%} DD {p.dd:.2%} ex3 {ex3:+.2%}",*rows[-1][-2:],flush=True)
    folder.mkdir(exist_ok=True,parents=True)
    save_csv(folder/"trades.csv",HEADER,ledger(plans["flow"].trades))
    save_csv(folder/"daily.csv","day_utc "+" ".join(plans),daily)
    save_csv(folder/"summary.csv","scenario return dd ex3 trades days",rows)


if __name__=="__main__":
    replay("2021-01","2022-01",CONTROL,OUT/"new")
    replay("2021-01","2022-01",ASSETS,OUT/"earlier")
    replay("2022-01","2025-01",ASSETS,OUT/"research")
    replay("2025-01","2026-12",ASSETS,OUT/"recent")
    replay("2022-01","2026-12",CONTROL,OUT/"control")
