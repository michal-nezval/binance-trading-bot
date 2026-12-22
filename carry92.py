"""Pokus 92 B: spot long + perpetual short, inkaso financování. Účetnictví po hodinách na jednom účtu."""
import json
from dataclasses import dataclass, replace
import numpy as np
import pandas as pd
from numba import njit
import trend91 as t


@dataclass(frozen=True)
class Costs:
    label: str = "normal"
    spot_fee: float = .0010
    perp_fee: float = .0005
    slip: float = .0005
    delay: int = 0
    share: float = .01
    cut: float = .02


NORMAL = Costs()
WORSE = Costs("worse", slip=.0015)
LATE = Costs("late", delay=2)
MARKETS = (NORMAL, WORSE, LATE)


@dataclass(frozen=True)
class Rules:
    days: int = 7               # okno průměrné sazby
    enter: float = .20          # roční sazba pro vstup
    leave: float = .05          # roční sazba pro výstup
    slots: int = 10
    gross: float = .65          # nejvýše na spotu, zbytek účtu je zajištění shortu
    perp_floor: float = 20e6    # medián denního obratu za 30 dní
    spot_floor: float = 2e6
    age: int = 30


class Data:
    def __init__(self, label, quote="USDT"):
        spots, spot = t.load("USDT", label)
        perps, perp = t.load("PERP", label)
        rate = np.load(t.ROOT / f"RATE-{label}.npy", mmap_mode="r")
        both = [x for x in perps if x in spots]
        i, j = [spots.index(x) for x in both], [perps.index(x) for x in both]
        self.names = both
        self.perp, self.rate = np.asarray(perp[:, j]), np.asarray(rate[:, j]).astype(float)
        n = len(self.perp)
        self.spot = np.asarray(spot[:n, i])
        if quote != "USDT":
            other, cube = t.load(quote, label)
            x = np.full_like(self.spot, np.nan)
            for k, name in enumerate(both):
                if name in other:
                    x[:, k] = cube[:n, other.index(name)]
            self.spot = x
        self.hours = len(self.spot)

    def tables(self, rules):
        """Filtr obratu a stáří po dnech, průměrná sazba po hodinách. Řádek h smí znát jen hodiny do h-1 a sazbu vyplacenou v h."""
        out = []
        for x, floor in ((self.spot, rules.spot_floor), (self.perp, rules.perp_floor)):
            d = t.daily(x)
            liquid = np.nan_to_num(t.rolling_median(d["quote"], 30))
            out.append((t.ages(d["close"], 3) >= rules.age) & (liquid >= floor) & d["fresh"])
        ok = np.zeros((self.hours, len(self.names)), bool)
        ok[24:] = np.repeat(out[0] & out[1], 24, 0)[:self.hours - 24]
        paid = np.nan_to_num(self.rate)
        seen = np.isfinite(self.rate)
        total = np.cumsum(paid, 0)
        n = rules.days * 24
        mean = np.full_like(total, np.nan)
        mean[n:] = (total[n:] - total[:-n]) / rules.days * 365
        count = np.cumsum(seen, 0)
        enough = np.zeros_like(ok)
        enough[n:] = (count[n:] - count[:-n]) >= rules.days * 3 * .8
        return ok, np.where(enough, mean, np.nan)


def filled(x):
    return pd.DataFrame(x).ffill().to_numpy()


def ends(alive, gap=72):
    gone = np.zeros_like(alive)
    n = len(alive)
    for j in range(alive.shape[1]):
        ix = np.flatnonzero(alive[:, j])
        if len(ix):
            e = ix[np.flatnonzero(np.diff(np.append(ix, n + 1000)) > gap)]
            gone[e[e + 1 < n] + 1, j] = True
    return gone


@njit(cache=True)
def ledger(ok, mean, rate, sc, pc, sp, pp, sv, pv, gone, enter, leave, slots, gross, sfee, pfee, slip, delay, share, cut, cash0, first, minimum):
    """Každou hodinu ocenění a platby, rozhodnutí v hodinách 0, 8, 16. Obě nohy ve stejné hodině a stejném množství."""
    n, m = ok.shape
    su, pu = np.zeros(m), np.zeros(m)                 # kusy spotu, kusy shortu
    cash = cash0
    equity, used = np.full(n, np.nan), np.zeros(n)
    fund, cost, turn = np.zeros(n), np.zeros(n), np.zeros(n)
    log = []
    pnl = np.zeros(m)                                  # tok hotovosti otevřené dvojice
    for i in range(first, n):
        value, spot = cash, 0.0
        for j in range(m):
            if su[j] > 0 or pu[j] > 0:
                value += su[j] * sc[i - 1, j] - pu[j] * pc[i - 1, j]
                spot += su[j] * sc[i - 1, j]
        for j in range(m):                             # platba na začátku hodiny držiteli shortu
            if pu[j] > 0 and rate[i, j] == rate[i, j]:
                x = pu[j] * pc[i - 1, j] * rate[i, j]
                cash += x
                value += x
                fund[i] += x
                pnl[j] += x
        equity[i], used[i] = value, spot / value
        decide = i % 8 == 0
        room = gross * value - spot
        active = 0
        for j in range(m):
            active += su[j] > 0
        k = i + delay
        if k >= n:
            continue
        for j in range(m):
            if su[j] <= 0 and pu[j] <= 0:
                continue
            close = gone[i, j] or (decide and (not (mean[i, j] > leave) or not ok[i, j]))
            q = su[j]
            if not close:
                # příliš velká dvojice nebo málo volného zajištění shortů: zmenšit obě nohy
                size, goal = su[j] * sc[i - 1, j], gross * value / slots
                if spot > .75 * value:
                    q = su[j] * (1 - gross * value / spot)
                elif decide and size > 1.5 * goal:
                    q = su[j] * (1 - goal / size)
                else:
                    continue
            a, b = sp[k, j], pp[k, j]
            if gone[i, j] or not a > 0 or not b > 0:
                if not gone[i, j]:
                    continue
                q = su[j]
                a = sp[k, j] if sp[k, j] > 0 else sc[i - 1, j] * (1 - cut)
                b = pp[k, j] if pp[k, j] > 0 else pc[i - 1, j] * (1 + cut)
            else:
                q = min(q, share * sv[k, j] / a, share * pv[k, j] / b)
                if q * a < minimum and su[j] * a >= minimum:
                    continue
            c = q * a * (sfee + slip) + q * b * (pfee + slip)
            flow = q * a - q * b - c
            cash += flow
            pnl[j] += flow
            cost[i] += c
            turn[i] += q * a + q * b
            su[j] -= q
            pu[j] -= q
            done = su[j] * a < minimum * .01
            if done:
                su[j], pu[j] = 0.0, 0.0
                active -= 1
            log.append((i, j, -1.0, q, a, b, pnl[j] if done else 0.0, c))
            if done:
                pnl[j] = 0.0
        if decide and active < slots:
            order = np.argsort(np.where(np.isnan(mean[i]), 1e9, -mean[i]))
            for j in order:
                if active >= slots or not (mean[i, j] > enter):
                    break
                if su[j] > 0 or not ok[i, j] or gone[i, j]:
                    continue
                a, b = sp[k, j], pp[k, j]
                if not a > 0 or not b > 0:
                    continue
                spend = min(gross * value / slots, room, share * sv[k, j], share * pv[k, j])
                if spend < minimum:
                    continue
                q = spend / a
                c = q * a * (sfee + slip) + q * b * (pfee + slip)
                flow = -q * a + q * b - c
                cash += flow
                pnl[j] = flow
                su[j], pu[j] = q, q
                cost[i] += c
                turn[i] += q * a + q * b
                room -= spend
                active += 1
                log.append((i, j, 1.0, q, a, b, 0.0, c))
    return equity, used, fund, cost, turn, log


def simulate(data, rules, market=NORMAL, start="2020-02-01", cash=10_000.0, minimum=20.0, cache={}):
    key = (id(data), rules.days, rules.perp_floor, rules.spot_floor, rules.age)
    if key not in cache:
        cache[key] = data.tables(rules)
    ok, mean = cache[key]
    base = ("prices", id(data))
    if base not in cache:
        s, p = data.spot, data.perp
        with np.errstate(all="ignore"):
            cache[base] = (filled(s[..., t.C].astype(float)), filled(p[..., t.C].astype(float)),
                           s[..., t.Q].astype(float) / s[..., t.BASE], p[..., t.Q].astype(float) / p[..., t.BASE],
                           np.nan_to_num(s[..., t.Q].astype(float)), np.nan_to_num(p[..., t.Q].astype(float)),
                           ends(~np.isnan(s[..., t.C])) | ends(~np.isnan(p[..., t.C])))
    sc, pc, sp, pp, sv, pv, gone = cache[base]
    first = int((pd.Timestamp(start) - t.START) / pd.Timedelta("1h"))
    eq, used, fund, cost, turn, log = ledger(ok, mean, data.rate, sc, pc, sp, pp, sv, pv, gone, rules.enter, rules.leave, rules.slots,
                                             rules.gross, market.spot_fee, market.perp_fee, market.slip, market.delay,
                                             market.share, market.cut, cash, first, minimum)
    index = t.START + pd.to_timedelta(np.arange(data.hours), "h")
    log = pd.DataFrame(log, columns=["hour", "asset", "side", "units", "spot", "perp", "pnl", "cost"])
    log["time"] = index[log.hour.astype(int)]
    log["asset"] = [data.names[int(k)] for k in log.asset]
    x = pd.DataFrame(dict(equity=eq, used=used, funding=fund, cost=cost, turnover=turn), index).iloc[first:]
    return x, log


def stats(x, log):
    day = x.equity[x.index.hour == 0]
    r = day.pct_change().dropna()
    years = (x.index[-1] - x.index[0]).days / 365.25
    ends_ = x.equity.groupby(x.index.year).last()
    year = (ends_ / ends_.shift(fill_value=x.equity.iloc[0]) - 1).round(3).rename(index=str).to_dict()
    month = x.equity.groupby(x.index.to_period("M")).last()
    done = log[(log.side < 0) & (log.pnl != 0)]
    return dict(cagr=(x.equity.iloc[-1] / x.equity.iloc[0]) ** (1 / years) - 1, dd=(1 - x.equity / x.equity.cummax()).max(),
                sharpe=r.mean() / r.std() * 365 ** .5 if r.std() > 0 else 0, trades=len(log), win=(done.pnl > 0).mean() if len(done) else 0,
                used=x.used.mean(), fund=(x.funding / x.equity).sum() / years, cost=(x.cost / x.equity).sum() / years,
                mplus=(month.pct_change().dropna() > 0).mean(), weeks=log.time.dt.to_period("W").nunique() / max(1, x.index.to_period("W").nunique()) if len(log) else 0,
                top3=np.prod(1 + r.sort_values()[:-3]) - 1, **year)
