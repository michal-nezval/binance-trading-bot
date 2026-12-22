"""Pokus 92 A: zrcadlový trend na perpetualech s parametry zmrazenými v plánu 91. Včetně financování."""
import warnings
import numpy as np
import pandas as pd
from numba import njit
import hourly91 as h
import trend91 as t

warnings.simplefilter("ignore", RuntimeWarning)


@njit(cache=True)
def ledger(w, act, close, price, volume, rate, gone, fee, slip, share, cut, band, cash0, minimum, delay, first):
    """Kusy se znaménkem. Vázaná hotovost nehraje roli, dokud součet pozic nepřesáhne velikost účtu."""
    n, m = w.shape
    units = np.zeros(m)
    cash = cash0
    equity, gross, net = np.full(n, np.nan), np.zeros(n), np.zeros(n)
    fund, cost, turn = np.zeros(n), np.zeros(n), np.zeros(n)
    count = 0
    trades = np.zeros(n, np.int32)
    legs = np.zeros((n, 2))                       # zisk dlouhých a krátkých pozic za hodinu včetně financování
    for i in range(first, n):
        value = cash
        for j in range(m):
            if units[j] != 0:
                value += units[j] * close[i - 1, j]
        for j in range(m):
            if units[j] != 0:
                side = 0 if units[j] > 0 else 1
                if i - 2 >= 0:
                    legs[i, side] += units[j] * (close[i - 1, j] - close[i - 2, j]) / value
                if rate[i, j] == rate[i, j]:
                    x = -units[j] * close[i - 1, j] * rate[i, j]
                    cash += x
                    value += x
                    fund[i] += x
                    legs[i, side] += x / value
        equity[i] = value
        k = i + delay
        for j in range(m):
            if units[j] != 0:
                gross[i] += abs(units[j]) * close[i - 1, j] / value
                net[i] += units[j] * close[i - 1, j] / value
            if units[j] != 0 and gone[i, j]:
                now = units[j] * close[i - 1, j]
                c = abs(now) * (cut + fee)
                cash += now - c
                cost[i] += c
                turn[i] += abs(now)
                units[j] = 0.0
                trades[i] += 1
                continue
            if not act[i, j] or gone[i, j] or k >= n:
                continue
            p = price[k, j]
            if not p > 0 or not close[i - 1, j] > 0:
                continue
            now, goal = units[j] * close[i - 1, j], w[i, j] * value
            step = goal - now
            flip = now * goal < 0 or goal == 0
            if step == 0 or (not flip and abs(step) < band * value and not (now == 0 and abs(goal) >= .5 * band * value)):
                continue
            q = min(abs(step) / close[i - 1, j], share * volume[k, j] / p)
            if q * p < minimum and not goal == 0:
                continue
            if step < 0:
                q = -q
            c = abs(q) * p * (fee + slip)
            cash -= q * p + c
            units[j] += q
            if abs(units[j]) * p < 1e-6 * value:
                units[j] = 0.0
            cost[i] += c
            turn[i] += abs(q) * p
            trades[i] += 1
    return equity, gross, net, fund, cost, turn, trades, legs


class Panel(h.Panel):
    def __init__(self, label, keep=40):
        super().__init__("PERP", label, keep=keep)
        import json
        names = json.loads((t.ROOT / "PERP-names.json").read_text())
        rate = np.load(t.ROOT / f"RATE-{label}.npy", mmap_mode="r")
        self.rate = np.asarray(rate[:self.hours, [names.index(x) for x in self.names]]).astype(float)


def targets(p, plan, side="both"):
    n, m = p.hours, len(p.names)
    w, act = np.zeros((n, m)), np.zeros((n, m), bool)
    for hour in plan.phases:
        d, age = p.day(hour)
        member, sigma, _ = t.universe(d, age, plan.trend)
        up = np.mean([t.donchian(d["close"], age, k) for k in plan.trend.lookbacks], 0)
        down = np.mean([t.donchian(1 / d["close"], age, k) for k in plan.trend.lookbacks], 0)
        vote = {"both": up - down, "long": up, "short": -down}[side]
        with np.errstate(all="ignore"):
            x = vote * member * np.minimum(plan.trend.target / sigma, 1.5) / plan.trend.count
        x = np.clip(np.where(np.isfinite(x), x, 0), -plan.trend.cap, plan.trend.cap)
        x *= np.minimum(1, plan.trend.gross / np.maximum(np.abs(x).sum(1, keepdims=True), 1e-12)) / len(plan.phases)
        at = hour + 24 * (np.arange(len(x)) + 1)
        level = np.zeros((n + 48, m))
        for a, row in zip(at, x):
            level[a:a + 24] = row
        w += level[:n]
        act[at[at < n]] = True
    return w, act


MARKETS = tuple(t.replace(m, fee=.0005) for m in t.MARKETS)


def simulate(p, w, act, plan, market=MARKETS[0], start="2020-02-01", cash=10_000.0, minimum=10.0):
    first = int((pd.Timestamp(start) - t.START) / pd.Timedelta("1h"))
    out = ledger(w, act, p.close, p.price, p.volume, p.rate, p.gone, market.fee, market.slip, market.share, market.cut, plan.band,
                 cash, minimum, market.delay, first)
    index = t.START + pd.to_timedelta(np.arange(p.hours), "h")
    x = pd.DataFrame(dict(zip(("equity", "gross", "net", "funding", "cost", "turnover", "trades"), out[:7])), index)
    x["long"], x["short"] = out[7].T
    return x.iloc[first:]


def stats(x):
    day = x.equity[x.index.hour == 0]
    r = day.pct_change().dropna()
    years = (x.index[-1] - x.index[0]).days / 365.25
    ends = x.equity.groupby(x.index.year).last()
    year = (ends / ends.shift(fill_value=x.equity.iloc[0]) - 1).round(3).rename(index=str).to_dict()
    return dict(cagr=(x.equity.iloc[-1] / x.equity.iloc[0]) ** (1 / years) - 1, dd=(1 - x.equity / x.equity.cummax()).max(),
                sharpe=r.mean() / r.std() * 365 ** .5, trades=int(x.trades.sum()), gross=x.gross.mean(), net=x.net.mean(),
                fund=(x.funding / x.equity).sum() / years, cost=(x.cost / x.equity).sum() / years,
                long=x.long.sum() / years, short=x.short.sum() / years, top3=np.prod(1 + r.sort_values()[:-3]) - 1, **year)


if __name__ == "__main__":
    p, plan = Panel("dev"), h.frozen()
    rows = []
    for side in ("both", "long", "short"):
        w, act = targets(p, plan, side)
        for m in MARKETS:
            rows.append(dict(var=side, market=m.label, **stats(simulate(p, w, act, plan, m))))
    h.show(pd.DataFrame(rows))
