"""Jednorázové vyhodnocení zmrazeného plánu 91. Bez --open běží jen zkouška na vývojových datech."""
import argparse, json
from dataclasses import replace
import numpy as np
import pandas as pd
import hourly91 as h
import trend91 as t


def daily_series(r):
    s = pd.Series(r.equity, r.index)
    return s[s.index.hour == 0]


def bootstrap(r, draws=5000, block=28, seed=91):
    """Interval ročního výnosu z převzorkování 28denních bloků."""
    x = np.log1p(daily_series(r).pct_change().dropna().to_numpy())
    rng = np.random.default_rng(seed)
    k = int(np.ceil(len(x) / block))
    at = rng.integers(0, len(x), (draws, k))
    ix = (at[..., None] + np.arange(block)).reshape(draws, -1)[:, :len(x)] % len(x)
    y = np.exp(x[ix].mean(1) * 365) - 1
    return np.quantile(y, [.025, .5, .975]).round(3).tolist() + [round(float((y > 0).mean()), 3)]


def passive(p, plan, w, allowed, market, start):
    """Stejné měny a průměrná expozice bez časování: váhy bez hlasů trendu, zmenšené na stejný průměr."""
    n, m = p.hours, len(p.names)
    d, age = p.day(0)
    ok = None if allowed is None else allowed(0, len(d["close"]))
    member, sigma, _ = t.universe(d, age, plan.trend, ok)
    x = t.size(member.astype(float), sigma, np.ones(len(member)), replace(plan.trend, gate="none"))
    base, act = np.zeros((n, m)), np.zeros((n, m), bool)
    for i, row in enumerate(x[:-1]):
        base[24 * (i + 1):24 * (i + 2)] = row
        act[24 * (i + 1)] = True
    first = int((pd.Timestamp(start) - t.START) / pd.Timedelta("1h"))
    base *= w[first:].sum(1).mean() / base[first:].sum(1).mean()
    return h.simulate(p, base, act, plan, market, start)


def bitcoin(p, start):
    j = p.names.index("BTC")
    s = pd.Series(p.close[:, j], t.START + pd.to_timedelta(np.arange(p.hours) + 1, "h"))[start:]
    s = s / s.iloc[0] * 10_000 * .9985
    years = (s.index[-1] - s.index[0]).days / 365.25
    return dict(cagr=(s.iloc[-1] / 10_000) ** (1 / years) - 1, dd=(1 - s / s.cummax()).max(), final=s.iloc[-1])


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--open", action="store_true")
    a = a.parse_args()
    label, start = ("full", "2025-01-01") if a.open else ("dev", "2024-01-01")
    out = t.ROOT / ("holdout" if a.open else "rehearsal")
    out.mkdir(exist_ok=True)
    rows, extra = [], {}
    for quote in ("USDT", "USDC"):
        p = h.Panel("USDT", label)
        allowed = p.trade_on("USDC", label) if quote == "USDC" else None
        for name in ("hlavni", "vedlejsi_obranna"):
            plan = h.frozen(name)
            w, act = h.targets(p, plan, allowed)
            for market in t.MARKETS:
                r = h.simulate(p, w, act, plan, market, start)
                key = f"{quote}-{name}-{market.label}"
                rows.append(dict(trh=quote, var=name, market=market.label, **h.stats(r), **t.yearly(r)))
                extra[key] = bootstrap(r)
                if name == "hlavni":
                    r.log.to_csv(out / f"trades-{quote}-{market.label}.csv", index=False)
                    pd.DataFrame(dict(equity=r.equity, exposure=r.exposure), r.index).to_csv(out / f"equity-{quote}-{market.label}.csv")
            if name == "hlavni":
                r = passive(p, plan, w, allowed, t.NORMAL, start)
                rows.append(dict(trh=quote, var="bez-casovani", market="normal", **h.stats(r), **t.yearly(r)))
                r = h.simulate(p, w, act, plan, t.NORMAL, start, cash=100_000.0)
                rows.append(dict(trh=quote, var="kapital-100k", market="normal", **h.stats(r), **t.yearly(r)))
        extra[f"BTC-{quote}"] = {k: round(float(v), 4) for k, v in bitcoin(p, start).items()}
    x = pd.DataFrame(rows)
    x.to_csv(out / "summary.csv", index=False)
    (out / "extra.json").write_text(json.dumps(extra, indent=1))
    h.show(x)
    print(json.dumps(extra))


if __name__ == "__main__":
    main()
