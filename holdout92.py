"""Jednorázové vyhodnocení plánu 92. Bez --open běží zkouška na roce 2024 z vývojového souboru."""
import argparse, json
from dataclasses import replace
import numpy as np
import pandas as pd
import carry92 as c
import hourly91 as h
import trend91 as t
import trend92 as r


def plan(usdc=False):
    x = json.loads((t.ROOT.parents[1] / "plan92.json").read_text(encoding="utf-8"))
    return c.Rules(**{**x["financovani"], **(x["financovani_usdc"] if usdc else {})}), x["vaha_trendu"]


def daily(x):
    return x.equity[x.index.hour == 0].pct_change().dropna()


def summary(z):
    e = (1 + z).cumprod()
    years = len(z) / 365.25
    month = z.groupby(z.index.to_period("M")).apply(lambda v: (1 + v).prod() - 1)
    week = z.groupby(z.index.to_period("W")).apply(lambda v: (1 + v).prod() - 1)
    return dict(cagr=e.iloc[-1] ** (1 / years) - 1, celkem=e.iloc[-1] - 1, dd=(1 - e / np.maximum(e.cummax(), 1)).max(), sharpe=z.mean() / z.std() * 365 ** .5,
                mplus=(month > 0).mean(), wplus=(week > 0).mean(), nejhorsi_mesic=month.min(), top3=np.prod(1 + z.sort_values()[:-3]) - 1,
                **z.groupby(z.index.year).apply(lambda v: (1 + v).prod() - 1).rename(index=str).to_dict())


def bootstrap(z, draws=5000, block=28, seed=92):
    x = np.log1p(z.to_numpy())
    rng = np.random.default_rng(seed)
    at = rng.integers(0, len(x), (draws, int(np.ceil(len(x) / block))))
    ix = (at[..., None] + np.arange(block)).reshape(draws, -1)[:, :len(x)] % len(x)
    y = np.exp(x[ix].mean(1) * 365) - 1
    return np.quantile(y, [.025, .5, .975]).round(4).tolist() + [round(float((y > 0).mean()), 4)]


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--open", action="store_true")
    a = a.parse_args()
    label, start = ("full", "2025-01-01") if a.open else ("dev", "2024-01-01")
    out = t.ROOT / ("holdout92" if a.open else "rehearsal92")
    out.mkdir(exist_ok=True)
    p, tp = r.Panel(label), h.frozen()
    w, act = r.targets(p, tp)
    detail, rows, ci = [], [], {}
    trend = {}
    for m in r.MARKETS:
        x = r.simulate(p, w, act, tp, m, start)
        trend[m.label] = daily(x)
        detail.append(dict(cast="trend", trh="PERP", market=m.label, **r.stats(x)))
        x.to_csv(out / f"trend-{m.label}.csv")
    del p, w, act
    for quote in ("USDT", "USDC"):
        data = c.Data(label, quote)
        rules, k = plan(quote == "USDC")
        for m in c.MARKETS:
            x, log = c.simulate(data, rules, m, start)
            detail.append(dict(cast="financovani", trh=quote, market=m.label, **c.stats(x, log)))
            x.to_csv(out / f"carry-{quote}-{m.label}.csv")
            log.to_csv(out / f"carry-trades-{quote}-{m.label}.csv", index=False)
            a1, b = trend[m.label].align(daily(x), join="inner")
            for name, z in (("financovani", b), ("trend", a1), ("celek", k * a1 + b)):
                rows.append(dict(cast=name, trh=quote, market=m.label, **summary(z)))
                ci[f"{name}-{quote}-{m.label}"] = bootstrap(z)
    pd.DataFrame(rows).to_csv(out / "summary.csv", index=False)
    pd.DataFrame(detail).to_csv(out / "detail.csv", index=False)
    (out / "bootstrap.json").write_text(json.dumps(ci, indent=1))
    h.show(pd.DataFrame(rows).drop_duplicates())
    h.show(pd.DataFrame(detail))
    for key, v in ci.items():
        print(key, v)


if __name__ == "__main__":
    main()
