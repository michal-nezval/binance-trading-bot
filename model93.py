"""Kombinace příznaků pokusu 93: pevná lineární a průběžně učené modely (vždy jen z uzavřené minulosti)."""
import sys
import numpy as np
import pandas as pd
import cross93 as x
import hourly91 as h

HOLD = 3            # kolik dní dopředu se učí
FIXED = {"sazba3": 1.0, "sazba14": 1.0, "sila7": 1.0, "sila14": 1.0, "sila30": 1.0}


def ranks(p, f, ok):
    return {k: x.rank(v, ok) for k, v in f.items()}


def fixed(r, parts=FIXED):
    """Průměr rodiny financování a rodiny síly, každá poloviční váhu."""
    fund = [v for k, v in r.items() if k.startswith("sazba") and k in parts]
    trend = [v for k, v in r.items() if k.startswith(("sila", "maximum")) and k in parts]
    return (np.mean(fund, 0) if fund else 0) + (np.mean(trend, 0) if trend else 0)


def goal(p, ok, hold=HOLD):
    """Relativní výnos za `hold` dní po plnění včetně financování, dělený kolísáním, v pořadí uvnitř dne."""
    price = p.price(0)
    y = np.full_like(price, np.nan)
    y[:-hold] = price[hold:] / price[:-hold] - 1
    fund = pd.DataFrame(p.next).rolling(hold).sum().shift(-(hold - 1)).to_numpy()
    return x.rank(np.where(ok, (y - fund) / p.sigma(), np.nan), ok)


def state(p, ok):
    """Stav trhu společný všem měnám: trend a kolísání BTC, střední financování, rozptyl výnosů, šířka růstu."""
    b = np.log(p.close[:, p.names.index("BTC")])
    s = pd.Series(b)
    r7 = pd.DataFrame(np.log(p.close)).diff(7).where(ok)
    return np.stack([s.diff(30), s.diff(7), s.diff().rolling(20).std(), pd.DataFrame(p.fund).where(ok).rolling(3).mean().median(axis=1),
                     r7.std(axis=1), (r7 > 0).sum(axis=1) / np.maximum(ok.sum(1), 1)], -1).astype(np.float32)


def blend(p, r, ok, first="2021-01-01", context=False, holds=(1, 3, 7)):
    """Průměr pořadí modelů učených na různě dlouhý výhled."""
    return x.rank(np.where(ok, np.mean([learned(p, r, ok, "lgb", first, hold=k, extra=state(p, ok) if context else None)[0] for k in holds], 0), np.nan), ok)


def fit(p, r, ok, kind, start, hold=HOLD, extra=None, y=None, z=None):
    """Učení z dní, jejichž výsledek byl k začátku období `start` už celý známý."""
    from sklearn.linear_model import Ridge
    z = table(r, ok, extra) if z is None else z
    y = goal(p, ok, hold) if y is None else y
    past = np.flatnonzero(p.index <= start - pd.Timedelta(days=hold + 1))
    mask = ok[past]
    tx, ty = z[past][mask], y[past][mask]
    if kind == "ridge":
        return Ridge(alpha=len(tx) * .01, fit_intercept=False).fit(tx, ty)
    import lightgbm as lgb
    return lgb.LGBMRegressor(n_estimators=150, learning_rate=.03, num_leaves=15, min_child_samples=500, subsample=.7, subsample_freq=1,
                             colsample_bytree=.6, reg_lambda=10, n_jobs=2, random_state=93, verbose=-1).fit(tx, ty)


def table(r, ok, extra=None):
    z = np.stack([r[k] for k in r], -1).astype(np.float32)
    return z if extra is None else np.concatenate([z, np.repeat(extra[:, None], ok.shape[1], 1)], -1)


def learned(p, r, ok, kind="ridge", first="2021-01-01", months=3, hold=HOLD, extra=None):
    """Každé čtvrtletí nové učení z celé minulosti. Příklady, jejichž výsledek ještě nebyl znám, se vynechají."""
    names = list(r)
    z, y = table(r, ok, extra), goal(p, ok, hold)
    out = np.zeros(ok.shape)
    cuts = list(pd.date_range(first, p.index[-1], freq=f"{months}MS")) + [p.index[-1] + pd.Timedelta(days=1)]
    use = []
    for a, b in zip(cuts[:-1], cuts[1:]):
        now = np.flatnonzero((p.index >= a) & (p.index < b))
        m = fit(p, r, ok, kind, a, hold, y=y, z=z)
        if kind == "ridge":
            use.append(m.coef_)
        q = z[now]
        s = (m.booster_ if kind == "lgb" else m).predict(q.reshape(-1, q.shape[-1])).reshape(q.shape[:2])
        out[now] = np.where(ok[now], s, 0)
    return x.rank(np.where(ok, out, np.nan), ok), pd.DataFrame(use, columns=names) if use else None


if __name__ == "__main__":
    p = x.Panel("dev")
    f = x.features(p)
    rows = []
    for count in [int(k) for k in sys.argv[1:]] or [80]:
        ok = p.universe(count)
        r = ranks(p, f, ok)
        a, b = fixed(r), blend(p, r, ok)
        c = blend(p, r, ok, context=True)
        n = lambda v: x.rank(np.where(ok, v, np.nan), ok)
        scores = {"stromy137": b, "stromy137+stav": c, "smes": n(n(a) + b), "smes+stav": n(n(a) + c)}
        for k, s in scores.items():
            for smooth in (.1, .2):
                w = x.portfolio(s, ok, p.sigma(), smooth=smooth)
                for m in x.MARKETS:
                    rows.append(dict(kos=count, model=k, hlad=smooth, market=m.label, **x.stats(x.evaluate(p, w, m, "2021-01-02"))))
    h.show(pd.DataFrame(rows))
