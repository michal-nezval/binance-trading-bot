"""Offline cross-sectional signal experiment. Training never uses the evaluation month."""
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from audit import HEADER, ledger
from engine import CAPITAL, Costs
from flow_screen import lag, load_assets, trailing
from market import Bar, STEP, stamp, utc
from report import save_csv
from reversal import Plan, Portfolio, VOLUME_SHARE
from spot_archive import ASSETS, CONTROL, DAY, months

BEGIN, EVAL, END = "2021-01", "2022-01", "2026-12"
ORIGIN = stamp(BEGIN+"-01")
OUT = Path("reports/walkforward")
SIZING = {"reserve":(.20,.60,.01),"size35":(.35,.85,.01),"size50":(.50,.95,.01),
          "size95":(.95,.95,.01),"cap50":(.50,.95,.005),"cap25":(.50,.95,.0025)}


def offset(month):
    return (stamp(month+"-01")-ORIGIN)//STEP


@dataclass
class Events:
    time: np.ndarray
    asset: np.ndarray
    features: np.ndarray
    shock: np.ndarray
    peer: np.ndarray


def candidates(a):
    op, hi, lo, cl, volume, buy = a
    hourly = cl / lag(cl, 4) - 1
    four = cl / lag(cl, 16) - 1
    relative = hourly - hourly.mean(axis=0)
    mean = lag(trailing(volume, 96), 1) / 96
    multiple = volume / np.maximum(1, mean)
    move = (hourly <= -.02) | (four <= -.04) | (relative <= -.015)
    valid = (multiple >= 2) & (np.arange(cl.shape[1]) % 96 < 90)
    t, j = np.nonzero((move & valid).T)
    take = j, t
    one = hourly[take]
    rel = relative[take]
    big = (one <= -.08) | (four[take] <= -.10)
    flow = buy[take] / volume[take]
    strength = (cl[take]-lo[take])/np.maximum(hi[take]-lo[take], 1e-10)
    x = np.column_stack((
        np.ones(len(t)), one/.04, four[take]/.06, rel/.03,
        (cl[take]/op[take]-1)/.03, (hi[take]-lo[take])/cl[take]/.04,
        (cl[take]/cl[j,t-96]-1)/.10, np.log2(multiple[take])/3,
        (flow-.5)*5, strength-.5, np.maximum(-rel-.025, 0)/.03,
        np.maximum(-one-.04, 0)/.04,
    ))
    if not np.all(np.isfinite(x)):
        raise ValueError("Invalid training features")
    return Events(t, j, np.clip(x, -4, 4), big & (multiple[take]>=4),
                  (big | (rel<=-.04)) & (multiple[take]>=4))


def targets(a, events):
    """Net return per candidate. Every position expires by 23:45 of its signal day."""
    op, _, lo = a[:3]
    p = Plan()
    j, entry = events.asset, events.time+2
    end = np.minimum(entry+p.hold, entry//96*96+95)
    buy = op[j,entry]
    floor = buy*(1-p.stop)
    sell = op[j,end].copy()
    active = np.ones(len(j), dtype=bool)
    for k in range(p.hold):
        i = np.minimum(entry+k, end)
        hit = active & (i<end) & (lo[j,i]<=floor)
        sell[hit] = np.minimum(floor[hit],op[j[hit],i[hit]])
        active[hit] = False
    return sell*p.costs.sell/(buy*p.costs.buy)-1


def predict(events, y, boundaries):
    """Expanding ridge regression, capped labels, one aggregate weight per day."""
    t, x = events.time, events.features
    score = np.full(len(t), np.nan)
    history = []
    for left, right in zip(boundaries,boundaries[1:]):
        if left%96 or right%96 or right<=left:
            raise ValueError("Expected complete UTC days")
        n, stop = t.searchsorted([left, right])
        train = x[:n]
        days, idx, count = np.unique(t[:n]//96, return_inverse=True, return_counts=True)
        if len(days)<30:
            continue
        weighted = train.T / count[idx]
        shrink = np.eye(x.shape[1])*25
        shrink[0,0] = 0
        coef = np.linalg.solve(weighted@train + shrink, weighted@np.clip(y[:n],-.08,.08))
        score[n:stop] = x[n:stop]@coef
        history.append([utc(ORIGIN+left*STEP)[:7],len(days),n,*coef])
    return score, history

class Replay(Portfolio):
    """Reuse the paper execution engine on days with eligible signals."""

    def _hits(self, prices):
        return self.selected if prices[self.assets[0]].t == self.signal else ()

    def allocation(self, asset, budget):
        size = min(budget, self.capacity[asset] * self.plan.costs.buy)
        return size if size >= 10*self.plan.costs.buy else 0.


def replay(a, assets, events, mask, start, end, plan=Plan(), *, reserve=0.):
    if start%96 or end%96 or not 0<=start<end<=a.shape[2]:
        raise ValueError("Invalid date range")
    account = Replay(plan, assets=assets)
    daily = np.zeros((end-start)//96)
    valid = mask & (events.time>=start) & (events.time<end)
    valid &= events.time%96 + 1 + plan.wait < 92
    times, ids = events.time[valid], events.asset[valid]
    unique, first = np.unique(times//96, return_index=True)
    for day, k in zip(unique, first):
        t = times[k]
        entry = t + 1 + plan.wait
        stop = times.searchsorted(t, side="right")
        group = ids[k:stop]
        selected = tuple(assets[j] for j in group)
        # Intervening bars have no positions or eligible orders. No history-based
        # decisions here, since the causal signal series has already been computed.
        if account.pending or account.positions:
            raise ValueError("Position carried across days")
        account.last = None
        account.triggered = False
        account.history.clear()
        account.assets = selected
        account.selected = selected
        account.signal = ORIGIN + t*STEP
        account.capacity = {assets[j]: a[4,j,entry-1]/15*VOLUME_SHARE for j in group}
        if reserve:
            # At 1%, allow 30 minutes at 0.5% of lower-quartile turnover.
            for j in group:
                history = a[4,j,t-96:t]
                if len(history)!=96 or not np.isfinite(history).all():
                    raise ValueError("Incomplete turnover history")
                limit = reserve * np.quantile(history,.25)
                account.capacity[assets[j]] = min(account.capacity[assets[j]],limit)
        previous = account.cash
        for i in range(t, min(entry+plan.hold,day*96+95)+1):
            prices = {assets[j]:Bar(ORIGIN+i*STEP,*a[:4,j,i]) for j in group}
            account.step(prices)
        daily[day-start//96] = account.cash/previous-1
    account.reconcile()
    return account, daily


def experiment(a, assets, folder):
    folder.mkdir(parents=True,exist_ok=True)
    e = candidates(a)
    boundaries = [offset(m) for m in months(EVAL, END)] + [offset(END)]
    score, history = predict(e,targets(a,e),boundaries)
    save_csv(folder/"training.csv",
             "month days events intercept hour four relative candle range day volume buy strength rel_tail hour_tail",
             history)
    variants = {"volume":e.shock, "peers":e.peer, **dict.fromkeys(SIZING,e.peer), "ridge":score>=.01,
                "union":e.peer | (score>=.01), "gate":e.peer & (score>0)}
    summary = []
    start, end = boundaries[0], boundaries[-1]
    columns = {}
    for model, mask in variants.items():
        for case, plan in [("base",Plan()), ("double",Plan(costs=Costs(.002,.001))),
                           ("late",Plan(wait=2))]:
            fraction = 0.
            if model in SIZING:
                w,cap,fraction = SIZING[model]
                plan = replace(plan,per_asset=w,cap=cap)
            account,d = replay(a,assets,e,mask,start,end,plan,reserve=fraction)
            total = account.cash/CAPITAL
            cagr = total**(365.2425/len(d))-1
            ex3 = np.prod(1+np.sort(d)[:-3])-1
            summary.append([model,case,len(account.trades),np.count_nonzero(d),
                            total-1,cagr,account.dd,account.low_dd,ex3])
            if case=="base":
                columns[model]=d
                save_csv(folder/(model+".csv"),HEADER,ledger(account.trades))
            print(f"{model:8} {case:6} {len(account.trades):4}",*(f"{v:7.2%}" for v in summary[-1][4:]))
    save_csv(folder/"summary.csv","model case trades days total cagr close_dd low_dd ex3",summary)
    save_csv(folder/"daily.csv","day_utc "+" ".join(columns),
             ([utc(ORIGIN+start*STEP+i*DAY)[:10],*r] for i,r in enumerate(zip(*columns.values()))))


if __name__=="__main__":
    for name, assets in (("main", ASSETS), ("control", CONTROL)):
        print(name)
        experiment(load_assets(assets,BEGIN,END), assets, OUT/name)
