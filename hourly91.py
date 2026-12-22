"""Hodinová simulace účtu 91: denní trend a nákupy po prudkém propadu na společné hotovosti."""
import json, warnings
from dataclasses import dataclass, replace
import numpy as np
import pandas as pd
from numba import njit
import trend91 as t

warnings.simplefilter("ignore", RuntimeWarning)


@dataclass(frozen=True)
class Plan:
    trend: t.Rules = t.Rules()
    phases: tuple = (0,)        # hodiny UTC, ve kterých se rozhoduje o části trendu
    dip_size: float = 0.0       # váha jednoho nákupu po propadu, 0 = vypnuto
    dip_back: int = 24
    dip_k: float = 2.0
    dip_hold: int = 24
    dip_total: float = 0.5
    dip_market: bool = False
    dip_count: int = 30
    band: float = 0.01


class Panel:
    """Zúžené tabulky na měny, které někdy patřily mezi 40 nejobchodovanějších."""

    def __init__(self, quote, label, allowed=None, execution=None, keep=40):
        names, cube = t.load(quote, label)
        cache = t.ROOT / f"panel-{quote}-{label}{'' if keep == 40 else keep}.npz"
        if cache.exists():
            use = np.load(cache)["use"]
        else:
            d = t.daily(cube)
            member, _, _ = t.universe(d, t.ages(d["close"], 3), t.Rules(count=keep))
            use = np.flatnonzero(member.any(0))
            np.savez(cache, use=use)
        self.names = [names[i] for i in use]
        self.cube = np.asarray(cube[:, use])
        self.hours = len(self.cube) // 24 * 24
        self.days = {}
        self.set_marks(self.cube[:self.hours, :, t.C].astype(float))
        self.set_execution(self.cube)

    def set_marks(self, close):
        self.close = pd.DataFrame(close).ffill().to_numpy()
        self.alive = ~np.isnan(close)
        self.gone = np.zeros_like(self.alive)
        for j in range(close.shape[1]):
            ix = np.flatnonzero(self.alive[:, j])
            if len(ix):
                ends = ix[np.flatnonzero(np.diff(np.append(ix, self.hours + 1000)) > 72)]
                self.gone[ends[ends + 1 < self.hours] + 1, j] = True

    def set_execution(self, cube):
        x = cube[:self.hours]
        self.price = x[..., t.Q].astype(float) / x[..., t.BASE]
        self.volume = np.nan_to_num(x[..., t.Q].astype(float))

    def trade_on(self, quote, label, floor=200_000, age=30):
        """Signály zůstanou na USDT, ocenění a plnění přejde na jiný pár. Vrací filtr obchodovatelných měn."""
        names, cube = t.load(quote, label)
        x = np.full((self.hours, len(self.names), 6), np.nan, np.float32)
        for j, name in enumerate(self.names):
            if name in names:
                x[:, j] = cube[:self.hours, names.index(name)]
        self.set_execution(x)
        self.set_marks(x[..., t.C].astype(float))
        cache = {}

        def allowed(hour, days):
            if hour not in cache:
                d = t.daily(x, hour)
                liquid = np.nan_to_num(t.rolling_median(d["quote"], 30))
                cache[hour] = (t.ages(d["close"], 3) >= age) & (liquid >= floor) & d["fresh"]
            return cache[hour][:days]
        return allowed

    def day(self, hour):
        if hour not in self.days:
            d = t.daily(self.cube[:self.hours], hour)
            self.days[hour] = (d, t.ages(d["close"], 3))
        return self.days[hour]


@njit(cache=True)
def dips(z, ok, k, hold, size, total, prev_gone):
    """Cílové váhy nákupů po propadu. Rozhodnutí v hodině i používá údaje do i-1."""
    n, m = z.shape
    w, act = np.zeros((n, m), np.float32), np.zeros((n, m), np.bool_)
    left = np.zeros(m, np.int32)
    for i in range(n):
        used = 0.0
        for j in range(m):
            if left[j] > 0:
                left[j] -= 1
                if left[j] == 0 or prev_gone[i, j]:
                    left[j] = 0
                    act[i, j] = True
                else:
                    used += size
        order = np.argsort(z[i])
        for j in order:
            if not (z[i, j] < -k):
                break
            if ok[i, j] and left[j] == 0 and not act[i, j] and used + size <= total + 1e-9:
                left[j] = hold
                act[i, j] = True
                used += size
        for j in range(m):
            if left[j] > 0:
                w[i, j] = size
    return w, act


@njit(cache=True)
def ledger(w, act, close, price, volume, gone, fee, slip, share, cut, band, cash0, minimum, delay, first):
    """Hodinu po hodině. close[i-1] je poslední známá cena, price[i+delay] cena plnění."""
    n, m = w.shape
    units, basis = np.zeros(m), np.zeros(m)
    cash = cash0
    equity, exposure = np.full(n, np.nan), np.zeros(n)
    turnover, costs = np.zeros(n), np.zeros(n)
    log = []
    need = np.zeros(m)
    pend = np.zeros(m, np.bool_)      # nedokončený pokyn kvůli omezenému obratu
    for i in range(first, n):
        value = cash
        for j in range(m):
            if units[j] > 0:
                value += units[j] * close[i - 1, j]
        equity[i] = value
        busy = False
        for j in range(m):
            need[j] = 0.0
            if units[j] > 0 and gone[i, j]:
                now = units[j] * close[i - 1, j]
                got = now * (1 - cut) * (1 - fee)
                log.append((i, j, -1.0, units[j], close[i - 1, j] * (1 - cut), got - basis[j], now - got))
                cash += got
                turnover[i] += now
                costs[i] += now - got
                units[j], basis[j] = 0.0, 0.0
                pend[j] = False
            if not (act[i, j] or pend[j]) or i + delay >= n or gone[i, j]:
                continue
            p = price[i + delay, j]
            if not p > 0 or not close[i - 1, j] > 0:
                pend[j] = units[j] > 0
                continue
            pend[j] = False
            now, goal = units[j] * close[i - 1, j], w[i, j] * value
            if goal < now:
                if goal > 0 and now - goal < band * value:
                    continue
                q = units[j] if goal <= 0 else (now - goal) / close[i - 1, j]
                room = share * volume[i + delay, j] / p
                if q > room:
                    q = room
                    pend[j] = True
                if (units[j] - q) * p < minimum and units[j] <= room:
                    q = units[j]
                if q * p < min(minimum, units[j] * p * 0.999):
                    continue
                gross = q * p
                got = gross * (1 - slip) * (1 - fee)
                part = basis[j] * q / units[j]
                log.append((i, j, -1.0, q, p, got - part, gross - got))
                cash += got
                turnover[i] += gross
                costs[i] += gross - got
                units[j] -= q
                basis[j] -= part
                if units[j] <= 1e-12:
                    units[j], basis[j] = 0.0, 0.0
            elif goal - now >= band * value or (units[j] == 0 and goal >= max(minimum, 0.5 * band * value)):
                need[j] = min(goal - now, share * volume[i + delay, j])
                busy = True
        if busy:
            total = need.sum() * (1 + slip) * (1 + fee)
            ratio = min(1.0, cash / total)
            for j in range(m):
                spend = need[j] * ratio
                if spend < minimum:
                    continue
                p = price[i + delay, j]
                paid = spend * (1 + slip) * (1 + fee)
                units[j] += spend / p
                basis[j] += paid
                cash -= paid
                turnover[i] += spend
                costs[i] += paid - spend
                log.append((i, j, 1.0, spend / p, p, 0.0, paid - spend))
        held = 0.0
        for j in range(m):
            if units[j] > 0:
                held += units[j] * close[i - 1, j]
        exposure[i] = held / value
    return equity, exposure, turnover, costs, log


def targets(p, plan, allowed=None):
    """Hodinové cílové váhy. Řádek i smí použít jen svíčky do hodiny i-1."""
    n, m = p.hours, len(p.names)
    w, act = np.zeros((n, m)), np.zeros((n, m), bool)
    for hour in plan.phases:
        d, age = p.day(hour)
        ok = None if allowed is None else allowed(hour, len(d["close"]))
        member, sigma, _ = t.universe(d, age, plan.trend, ok)
        votes = np.mean([t.donchian(d["close"], age, k) for k in plan.trend.lookbacks], 0)
        x = t.size(votes * member, sigma, votes[:, p.names.index("BTC")], plan.trend) / len(plan.phases)
        at = hour + 24 * (np.arange(len(x)) + 1)
        level = np.zeros((n + 24 * 2, m))
        for a, row in zip(at, x):
            level[a:a + 24] = row
        w += level[:n]
        act[at[at < n]] = True
    if plan.dip_size:
        d, age = p.day(0)
        ok = None if allowed is None else allowed(0, len(d["close"]))
        member, sigma, _ = t.universe(d, age, replace(plan.trend, count=plan.dip_count), ok)
        m1, s1 = np.zeros((n, m), bool), np.full((n, m), np.nan)
        m1[24:], s1[24:] = np.repeat(member, 24, 0)[:n - 24], np.repeat(sigma, 24, 0)[:n - 24]
        b = plan.dip_back
        z = np.full((n, m), np.nan)
        z[b + 1:] = np.log(p.close[b:-1] / p.close[:-b - 1]) / (s1[b + 1:] * np.sqrt(b / 8760))
        fresh = np.zeros_like(m1)
        fresh[1:] = p.alive[:-1]
        if plan.dip_market:
            mid = np.nanmedian(np.where(m1, z, np.nan), 1)
            z = np.where((mid < -plan.dip_k)[:, None], np.minimum(z, -plan.dip_k - 1e-6), np.nan)
        dw, da = dips(np.where(m1 & fresh, z, np.nan), m1 & fresh, plan.dip_k, plan.dip_hold, plan.dip_size, plan.dip_total, p.gone)
        w += dw
        act |= da
    return w, act


def simulate(p, w, act, plan, market=t.NORMAL, start="2019-01-01", cash=10_000.0, minimum=10.0):
    first = int((pd.Timestamp(start) - t.START) / pd.Timedelta("1h"))
    eq, ex, tu, co, log = ledger(w, act, p.close, p.price, p.volume, p.gone, market.fee, market.slip, market.share, market.cut,
                                 plan.band, cash, minimum, market.delay, first)
    index = t.START + pd.to_timedelta(np.arange(p.hours), "h")
    log = pd.DataFrame(log, columns=["hour", "asset", "side", "units", "price", "pnl", "cost"])
    log["time"] = index[log.hour.astype(int)]
    log["asset"] = [p.names[int(k)] for k in log.asset]
    return t.Result(index[first:], eq[first:], ex[first:], tu[first:], co[first:], log)


def stats(r):
    """Propad z hodinových hodnot, ostatní z denních."""
    hourly = pd.Series(r.equity, r.index)
    days = hourly.groupby(hourly.index.normalize()).first()
    pick = t.Result(days.index, days.to_numpy(), r.exposure, r.turnover, r.costs, r.log)
    out = t.stats(replace_series(pick, r))
    out["dd"] = (1 - hourly / hourly.cummax()).max()
    return out


def replace_series(pick, r):
    norm = r.index.normalize()
    pick.turnover = pd.Series(r.turnover / r.equity).groupby(norm).sum().to_numpy() * pick.equity
    pick.costs = pd.Series(r.costs / r.equity).groupby(norm).sum().to_numpy() * pick.equity
    return pick


def frozen(name="hlavni"):
    x = json.loads((t.ROOT.parents[1] / "plan91-trend.json").read_text(encoding="utf-8"))
    x = {**x["hlavni"], **(x[name] if name != "hlavni" else {})}
    rules = t.Rules(**{k: tuple(v) if isinstance(v, list) else v for k, v in x.items() if k in t.Rules.__dataclass_fields__ and k != "band"})
    return Plan(replace(rules, band=x["band"]), phases=tuple(x["phases"]), band=x["band"])


def table(p, plans, markets=t.MARKETS, start="2019-01-01", allowed=None):
    rows = []
    for label, plan in plans.items():
        w, act = targets(p, plan, allowed)
        for market in markets:
            r = simulate(p, w, act, plan, market, start)
            rows.append(dict(var=label, market=market.label, **stats(r), **t.yearly(r)))
    return pd.DataFrame(rows)


def show(x):
    with pd.option_context("display.width", 260, "display.max_columns", 50, "display.max_rows", 200):
        print(x.round(3).to_string(index=False))
