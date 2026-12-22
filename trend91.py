"""Pokus 91: diverzifikovaný trend na širokém koši. Signály, výběr měn a účetní simulace."""
import json
from dataclasses import dataclass, replace
from pathlib import Path
import numpy as np
import pandas as pd
from numba import njit

ROOT = Path(__file__).resolve().parent / "data" / "trend91"
START = pd.Timestamp("2017-08-17")
O, H, L, C, BASE, Q = range(6)


@dataclass(frozen=True)
class Market:
    label: str = "normal"
    fee: float = 0.0010
    slip: float = 0.0005
    delay: int = 0          # o kolik hodin později se plní
    share: float = 0.01     # nejvyšší podíl na obratu hodiny
    cut: float = 0.02       # srážka při zrušení páru


NORMAL = Market()
WORSE = Market("worse", slip=0.0020)
LATE = Market("late", delay=2)
MARKETS = (NORMAL, WORSE, LATE)


@dataclass(frozen=True)
class Rules:
    lookbacks: tuple = (5, 10, 20, 30, 60, 90, 150, 250, 360)
    count: int = 20         # počet měn v koši
    age: int = 60           # nejméně dní historie
    vol_days: int = 60
    target: float = 0.60    # roční volatilita, na kterou se škáluje jedna měna
    cap: float = 0.15       # nejvyšší váha jedné měny
    band: float = 0.01      # nejmenší změna váhy, kvůli které se obchoduje
    gross: float = 1.0
    gate: str = "none"      # filtr podle trendu BTC


def load(quote, label, names=None):
    cols = json.loads((ROOT / f"{quote}-names.json").read_text())
    cube = np.load(ROOT / f"{quote}-{label}.npy", mmap_mode="r")
    return cols, cube


def daily(cube, hour=0):
    """Denní svíčky končící v `hour` UTC. Řádek d končí v okamžiku START + (d+1) dní + hour."""
    n = (len(cube) - hour) // 24
    x = np.asarray(cube[hour:hour + n * 24]).reshape(n, 24, cube.shape[1], 6)
    with np.errstate(all="ignore"):
        import warnings
        warnings.simplefilter("ignore", RuntimeWarning)
        high, low = np.nanmax(x[..., H], 1), np.nanmin(x[..., L], 1)
        quote = np.nansum(x[..., Q].astype(np.float64), 1)
        last = 23 - np.argmax(~np.isnan(x[:, ::-1, :, C]), 1)
        close = np.take_along_axis(x[..., C], last[:, None], 1)[:, 0]
        fresh = ~np.isnan(x[:, -3:, :, C]).all(1)      # obchodovalo se v posledních třech hodinách dne
    return dict(high=high, low=low, close=close, quote=quote, fresh=fresh)


@njit(cache=True)
def ages(close, gap):
    """Počet dní od začátku souvislé řady. Mezera delší než `gap` dní nebo skok po mezeře začíná novou."""
    n, m = close.shape
    out = np.zeros((n, m), np.int32)
    for j in range(m):
        first, last = -1, -1
        for i in range(n):
            if np.isnan(close[i, j]):
                continue
            if last < 0 or i - last > gap:
                first = i
            elif i > last and (close[i, j] / close[last, j] > 8 or close[i, j] / close[last, j] < 0.02):
                first = i
            last = i
            out[i, j] = i - first + 1
    return out


@njit(cache=True)
def donchian(close, age, n):
    """Vstup na maximu závěrů za n dní, výstup pod posouvaným středem pásma."""
    days, m = close.shape
    on = np.zeros((days, m), np.float32)
    for j in range(m):
        state, stop = False, 0.0
        for i in range(days):
            p = close[i, j]
            if np.isnan(p) or age[i, j] < n:
                state = False
                continue
            up, low = p, p
            for k in range(max(0, i - n + 1), i):
                v = close[k, j]
                if not np.isnan(v):
                    up, low = max(up, v), min(low, v)
            mid = (up + low) / 2
            if state:
                stop = max(stop, mid)
                if p < stop:
                    state = False
            elif p >= up and up > low:
                state, stop = True, mid
            on[i, j] = state
    return on


def rolling_median(x, n):
    return pd.DataFrame(x).rolling(n, min_periods=max(5, n // 2)).median().to_numpy()


def volatility(close, n):
    r = pd.DataFrame(np.log(close)).diff()
    slow = r.rolling(n, min_periods=n // 2).std()
    fast = r.ewm(halflife=10, min_periods=10).std()
    return np.maximum(slow, fast).to_numpy() * np.sqrt(365)


def universe(d, age, rules, allowed=None):
    """Každý den nejobchodovanější měny podle mediánu obratu za předchozích 30 dní."""
    liquid = rolling_median(d["quote"], 30)
    sigma = volatility(d["close"], rules.vol_days)
    ok = (age >= rules.age) & d["fresh"] & (sigma > 0.10) & np.isfinite(sigma) & np.isfinite(liquid)
    if allowed is not None:
        ok &= allowed
    score = np.where(ok, liquid, -1.0)
    rank = (-score).argsort(1, kind="stable").argsort(1, kind="stable")
    return ok & (rank < rules.count), sigma, liquid


def weights(d, rules, names, allowed=None):
    age = ages(d["close"], 3)
    member, sigma, liquid = universe(d, age, rules, allowed)
    votes = np.mean([donchian(d["close"], age, n) for n in rules.lookbacks], 0)
    return size(votes * member, sigma, votes[:, names.index("BTC")], rules), votes, member


def size(signal, sigma, btc, rules):
    with np.errstate(all="ignore"):
        w = signal * np.minimum(rules.target / sigma, 1.5) / rules.count
    w = np.where(np.isfinite(w), w, 0.0)
    if rules.gate == "btc":
        w = w * btc[:, None]
    w = np.minimum(w, rules.cap)
    total = w.sum(1, keepdims=True)
    return w * np.minimum(1.0, rules.gross / np.maximum(total, 1e-12))


@njit(cache=True)
def account(w, mark, price, volume, gone, fee, slip, share, cut, band, cash0, minimum):
    """Den po dni: ocenění, nejdřív prodeje, potom nákupy za hotovost. Vrací řady účtu a deník."""
    days, m = w.shape
    units, basis = np.zeros(m), np.zeros(m)
    cash = cash0
    equity, exposure = np.zeros(days), np.zeros(days)
    turnover, costs = np.zeros(days), np.zeros(days)
    log = []
    last = np.zeros(m)
    for i in range(days):
        value = cash
        for j in range(m):
            if mark[i, j] > 0:
                last[j] = mark[i, j]
            value += units[j] * last[j]
        equity[i] = value
        held = 0.0
        # prodeje
        for j in range(m):
            if units[j] <= 0:
                continue
            now = units[j] * last[j]
            goal = w[i, j] * value
            if gone[i, j]:
                got = now * (1 - cut) * (1 - fee)
                log.append((i, j, -1.0, units[j], last[j] * (1 - cut), got - basis[j], now * (cut + fee)))
                cash += got
                turnover[i] += now
                costs[i] += now * (cut + fee)
                units[j], basis[j] = 0.0, 0.0
                continue
            p = price[i, j]
            if not p > 0:
                continue
            if goal > 0 and now - goal < band * value:
                continue
            if goal >= now:
                continue
            q = units[j] if goal <= 0 else (now - goal) / last[j]
            q = min(q, share * volume[i, j] / p)
            if q * p < minimum:
                continue
            if (units[j] - q) * p < minimum:
                q = units[j]
            got = q * p * (1 - slip) * (1 - fee)
            part = basis[j] * q / units[j]
            log.append((i, j, -1.0, q, p, got - part, q * p - got))
            cash += got
            turnover[i] += q * p
            costs[i] += q * p - got
            units[j] -= q
            basis[j] -= part
            if units[j] <= 1e-15:
                units[j], basis[j] = 0.0, 0.0
        # nákupy
        need = np.zeros(m)
        for j in range(m):
            if gone[i, j] or not price[i, j] > 0 or not last[j] > 0:
                continue
            now = units[j] * last[j]
            goal = w[i, j] * value
            if goal - now >= band * value or (now == 0 and goal >= max(minimum, 0.5 * band * value)):
                need[j] = min(goal - now, share * volume[i, j])
        total = need.sum() * (1 + slip) * (1 + fee)
        ratio = min(1.0, cash / total) if total > 0 else 0.0
        for j in range(m):
            spend = need[j] * ratio
            if spend < minimum:
                continue
            p = price[i, j]
            paid = spend * (1 + slip) * (1 + fee)
            units[j] += spend / p
            basis[j] += paid
            cash -= paid
            turnover[i] += spend
            costs[i] += paid - spend
            log.append((i, j, 1.0, spend / p, p, 0.0, paid - spend))
        for j in range(m):
            held += units[j] * last[j]
        exposure[i] = held / value
    return equity, exposure, turnover, costs, log


def fills(cube, days, hour, delay):
    """Průměrná cena a obrat hodiny následující po konci dne."""
    at = hour + (np.arange(days) + 1) * 24 + delay
    x = np.full((days, cube.shape[1], 6), np.nan, np.float32)
    ok = at < len(cube)
    x[ok] = cube[at[ok]]
    with np.errstate(all="ignore"):
        price = x[..., Q].astype(float) / x[..., BASE]
    return price, np.nan_to_num(x[..., Q].astype(float))


def vanished(d):
    """Pár, který se v posledním dni přestal obchodovat a už se do tří dnů nevrátil."""
    alive = ~np.isnan(d["close"])
    n = len(alive)
    gone = np.zeros_like(alive)
    for j in range(alive.shape[1]):
        ix = np.flatnonzero(alive[:, j])
        if len(ix):
            ends = ix[np.flatnonzero(np.diff(np.append(ix, n + 10)) > 3)]
            ends = ends[ends + 1 < n]
            gone[ends + 1, j] = True
    return gone


@dataclass
class Result:
    index: pd.DatetimeIndex
    equity: np.ndarray
    exposure: np.ndarray
    turnover: np.ndarray
    costs: np.ndarray
    log: pd.DataFrame


def run(w, d, cube, names, market=NORMAL, start="2019-01-01", stop=None, cash=10_000.0, hour=0, band=0.01, minimum=10.0, execution=None):
    price, volume = fills(cube if execution is None else execution, len(w), hour, market.delay)
    index = START + pd.to_timedelta(np.arange(len(w)) + 1, "D") + pd.Timedelta(hours=hour)
    use = (index >= pd.Timestamp(start)) & ((index <= pd.Timestamp(stop)) if stop else True) & (volume.sum(1) > 0)
    gone = vanished(d)
    eq, ex, tu, co, log = account(w[use].astype(float), d["close"][use].astype(float), price[use], volume[use], gone[use],
                                  market.fee, market.slip, market.share, market.cut, band, cash, minimum)
    log = pd.DataFrame(log, columns=["day", "asset", "side", "units", "price", "pnl", "cost"])
    log["time"] = index[use][log["day"].astype(int)]
    log["asset"] = [names[int(k)] for k in log["asset"]]
    return Result(index[use], eq, ex, tu, co, log)


def stats(r):
    eq = pd.Series(r.equity, r.index)
    day = eq.pct_change().dropna()
    years = (r.index[-1] - r.index[0]).days / 365.25
    active = pd.Series(1, r.log["time"]).groupby(level=0).size() if len(r.log) else pd.Series(dtype=float)
    weeks = pd.Series(r.index).dt.to_period("W").nunique()
    done = r.log[r.log.side < 0]
    return dict(cagr=(eq.iloc[-1] / eq.iloc[0]) ** (1 / years) - 1, dd=(1 - eq / eq.cummax()).max(),
                sharpe=day.mean() / day.std() * np.sqrt(365) if day.std() > 0 else 0.0,
                final=eq.iloc[-1], trades=len(r.log), weeks=pd.Series(active.index).dt.to_period("W").nunique() / weeks if len(active) else 0.0,
                exposure=r.exposure.mean(), turnover=(r.turnover / r.equity).sum() / years,
                cost=(r.costs / r.equity).sum() / years, win=(done.pnl > 0).mean() if len(done) else 0.0,
                top3=np.prod(1 + day.sort_values()[:-3]) - 1)


def yearly(r):
    eq = pd.Series(r.equity, r.index)
    ends = eq.groupby(eq.index.year).last()
    return (ends / ends.shift(fill_value=eq.iloc[0]) - 1).round(3).rename(index=str).to_dict()
