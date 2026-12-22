"""Pokus 93: tržně neutrální portfolio podle průřezového pořadí perpetualů."""
import json, warnings
from dataclasses import dataclass, replace
import numpy as np
import pandas as pd
import trend91 as t

warnings.simplefilter("ignore", RuntimeWarning)


@dataclass(frozen=True)
class Market:
    label: str = "normal"
    fee: float = .0005
    slip: float = .0005
    delay: int = 0


NORMAL, WORSE, LATE = Market(), Market("worse", slip=.0015), Market("late", delay=2)
MARKETS = (NORMAL, WORSE, LATE)


class Panel:
    """Denní tabulky. Řádek d popisuje den končící v okamžiku index[d], kdy se rozhoduje."""

    def __init__(self, label, keep=120):
        names, cube = t.load("PERP", label)
        rate = np.load(t.ROOT / f"RATE-{label}.npy", mmap_mode="r")
        d = t.daily(cube)
        liquid = t.rolling_median(d["quote"], 30)
        rank = (-np.nan_to_num(liquid)).argsort(1).argsort(1)
        use = np.flatnonzero(((rank < keep) & (liquid > 0)).any(0))
        self.names = [names[i] for i in use]
        self.d = {k: v[:, use] for k, v in d.items()}
        self.n = len(self.d["close"])
        self.index = t.START + pd.to_timedelta(np.arange(self.n) + 1, "D")
        self.liquid = liquid[:, use]
        self.age = t.ages(self.d["close"], 3)
        self.cube = np.asarray(cube[:self.n * 24, use])
        paid = np.nan_to_num(np.asarray(rate[:self.n * 24, use]).astype(float))
        # platby v hodinách 0 až 23 dne d; platba v 00:00 patří držiteli z předchozího dne
        self.fund = paid.reshape(self.n, 24, -1).sum(1)
        self.next = np.zeros_like(self.fund)          # platby od 01:00 dne d+1 do 00:00 dne d+2
        self.next[:-2] = paid.reshape(self.n, 24, -1)[1:-1, 1:].sum(1) + paid.reshape(self.n, 24, -1)[2:, 0]
        buy = self.cube[..., t.BASE].reshape(self.n, 24, len(use)).sum(1)
        self.close = pd.DataFrame(self.d["close"].astype(float)).ffill(limit=2).to_numpy()
        self.exec = {}
        self.crypto = None

    def only_crypto(self, label):
        """Oprava po otevření kontrolního období: jen mince, které ten den mají i spotový pár. Vyřadí akcie, indexy a komodity."""
        ok = np.zeros((self.n, len(self.names)), bool)
        for quote in ("USDT", "USDC"):
            names, cube = t.load(quote, label)
            for j, a in enumerate(self.names):
                if a in names:
                    c = ~np.isnan(np.asarray(cube[:self.n * 24, names.index(a), t.C]))
                    ok[:, j] |= c.reshape(self.n, 24).any(1)
        self.crypto = ok
        return self

    def price(self, delay):
        """Cena plnění rozhodnutí z konce dne d. Když se neobchoduje, poslední známá cena."""
        if delay not in self.exec:
            at = (np.arange(self.n) + 1) * 24 + delay
            p = np.full_like(self.close, np.nan)
            ok = at < len(self.cube)
            x = self.cube[at[ok]].astype(float)
            p[ok] = x[..., t.Q] / x[..., t.BASE]
            fill = np.vstack([p[:1], self.close[1:]])
            self.exec[delay] = pd.DataFrame(np.where(np.isfinite(p), p, self.close)).ffill(limit=5).to_numpy()
        return self.exec[delay]

    def universe(self, count, age=30, floor=5e6):
        ok = (self.age >= age) & self.d["fresh"] & (np.nan_to_num(self.liquid) >= floor)
        if self.crypto is not None:
            ok &= self.crypto
        sigma = self.sigma()
        ok &= np.isfinite(sigma) & (sigma > .10)
        rank = np.where(ok, -np.nan_to_num(self.liquid), 1).argsort(1, kind="stable").argsort(1, kind="stable")
        return ok & (rank < count)

    def sigma(self):
        if not hasattr(self, "_s"):
            self._s = t.volatility(self.close, 30)
        return self._s


def features(p):
    """Příznaky známé na konci dne d. Vyšší hodnota = očekávaný vyšší relativní výnos podle hypotézy, ne podle dat."""
    c, q = pd.DataFrame(np.log(p.close)), pd.DataFrame(np.nan_to_num(p.d["quote"]))
    r = c.diff()
    fund = pd.DataFrame(p.fund)
    sigma = pd.DataFrame(p.sigma())
    btc = p.names.index("BTC")
    m = r[btc]
    beta = r.rolling(60, min_periods=30).cov(m).div(m.rolling(60, min_periods=30).var(), axis=0)
    high = pd.DataFrame(p.d["high"].astype(float))
    out = {
        "obrat1": -(c - c.shift(1)) / sigma,
        "obrat3": -(c - c.shift(3)) / sigma,
        "sila7": (c - c.shift(7)) / sigma,
        "sila14": (c - c.shift(14)) / sigma,
        "sila30": (c - c.shift(30)) / sigma,
        "sila60": (c - c.shift(60)) / sigma,
        "maximum": c - np.log(high.rolling(60, min_periods=20).max()),
        "klid": -sigma,
        "loterie": -r.rolling(30, min_periods=15).max(),
        "beta": -beta,
        "sazba3": -fund.rolling(3).mean(),
        "sazba14": -fund.rolling(14).mean(),
        "stari": np.log(pd.DataFrame(p.age.astype(float)).clip(lower=1)),
        "objem": -(np.log(q.rolling(3).mean() + 1) - np.log(q.rolling(30, min_periods=15).mean() + 1)),
        "velikost": np.log(pd.DataFrame(p.liquid) + 1),
    }
    return {k: v.to_numpy(float) for k, v in out.items()}


def rank(x, ok):
    """Pořadí uvnitř dne od −0,5 do 0,5, mimo koš nula."""
    y = pd.DataFrame(np.where(ok & np.isfinite(x), x, np.nan)).rank(axis=1, pct=True)
    y = y.sub(y.mean(axis=1), axis=0)
    return y.fillna(0).to_numpy()


def portfolio(score, ok, sigma, smooth=1.0, gross=1.0, cap=.05):
    """Váhy úměrné skóre a nepřímo kolísání, longy a shorty každý polovina hrubé expozice."""
    n = len(score)
    raw = np.where(ok, score / np.clip(sigma, .3, 3), 0)
    out, w = np.zeros_like(raw), np.zeros(raw.shape[1])
    for i in range(n):
        x = raw[i]
        up, down = np.clip(x, 0, None), np.clip(-x, 0, None)
        if up.sum() > 0 and down.sum() > 0 and ok[i].sum() >= 10:
            goal = np.minimum(up / up.sum() * gross / 2, cap) - np.minimum(down / down.sum() * gross / 2, cap)
        else:
            goal = np.zeros_like(x)
        w = np.where(ok[i], w + smooth * (goal - w), 0)
        out[i] = w
    return out


def evaluate(p, w, market=NORMAL, start="2020-03-01"):
    """Denní výnos: od plnění po další plnění. Obrat zahrnuje i posun vah cenou."""
    price = p.price(market.delay)
    ret = np.zeros_like(price)
    ret[:-1] = price[1:] / price[:-1] - 1
    ret = np.where(np.isfinite(ret), ret, 0)
    pnl = w * ret
    fund = -w * p.next
    drift = np.vstack([np.zeros((1, w.shape[1])), w[:-1] * (1 + ret[:-1])]) / (1 + np.concatenate([[0], pnl[:-1].sum(1)]))[:, None]
    trade = np.abs(w - drift)
    cost = trade.sum(1) * (market.fee + market.slip)
    x = pd.DataFrame(dict(gross=pnl.sum(1), fund=fund.sum(1), cost=cost, turnover=trade.sum(1), long=np.where(w > 0, pnl, 0).sum(1),
                          short=np.where(w < 0, pnl, 0).sum(1), trades=(trade > 5e-4).sum(1)), p.index)
    x["net"] = x["gross"] + x.fund - x.cost
    return x[start:].iloc[:-2]


def stats(x):
    e = (1 + x.net).cumprod()
    years = len(x) / 365.25
    y = x.net.groupby(x.index.year).sum().rename(index=str)
    s = x.net.groupby(x.index.year).apply(lambda v: v.mean() / v.std() * 365 ** .5)
    return dict(cagr=e.iloc[-1] ** (1 / years) - 1, dd=(1 - e / e.cummax()).max(), sharpe=x.net.mean() / x.net.std() * 365 ** .5,
                hrube=x["gross"].sum() / years, fund=x.fund.sum() / years, cost=x.cost.sum() / years, obrat=x.turnover.mean(),
                top3=x.net.sort_values()[:-3].sum(), **y.to_dict())
