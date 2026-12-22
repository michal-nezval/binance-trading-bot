"""Pokus 107: klidnější držení BTC a ETH na spotu podle trendu a kolísání. Pravidla v PLAN107.md.

    python klid107.py            duben 2018 až prosinec 2024
    python klid107.py --open     leden 2025 až 20. prosinec 2026, jen po zmrazení
"""
import json, sys
from dataclasses import dataclass, replace
from pathlib import Path
import numpy as np
import pandas as pd
import trend91 as t

COINS = ("BTC", "ETH")


@dataclass(frozen=True)
class Rules:
    lengths: tuple = (20, 50, 100, 200)
    vol: float = .20
    days: int = 30
    share: float = .5
    band: float = .05


def data(label):
    """Denní závěry v 0 UTC a střední cena následující hodiny."""
    names, cube = t.load("USDT", label)
    x = np.asarray(cube[:len(cube) // 24 * 24, [names.index(a) for a in COINS]], float)
    n = len(x) // 24
    close = pd.DataFrame(x[..., t.C]).ffill().to_numpy()[23::24]
    fill = np.full_like(close, np.nan)
    fill[:-1] = (x[24::24, :, t.Q] / x[24::24, :, t.BASE])                     # řádek d: plnění hodinu po konci dne d
    index = t.START + pd.to_timedelta(np.arange(n) + 1, "D")
    fill = np.where(np.isfinite(fill), fill, close)
    return pd.DataFrame(close, index, COINS), pd.DataFrame(fill, index, COINS)


def target(close, r):
    trend = sum((close > close.rolling(k).mean()).astype(float) for k in r.lengths) / len(r.lengths)
    sigma = np.log(close).diff().rolling(r.days).std() * 365 ** .5
    return r.share * trend * (r.vol / sigma).clip(upper=1)


def account(fill, goal, r, fee, slip, first):
    """Účet v kusech. Vrací hodnotu na konci každého dne, podíl v kryptu a počet obchodů."""
    cash, units, rows, last = 1.0, np.zeros(2), [], goal.index.get_loc(pd.Timestamp(first))
    for d in range(last, len(fill) - 1):
        price, worth = fill.iloc[d].to_numpy(), cash + (units * fill.iloc[d].to_numpy()).sum()
        trades = 0
        for j in range(2):
            have, want = units[j] * price[j] / worth, float(goal.iat[d, j])
            if (want == 0 and units[j] > 0) or abs(want - have) >= r.band:
                change = (want - have) * worth
                units[j] = want * worth / price[j]               # po úplném prodeji nesmí zůstat zbytek
                cash -= change + abs(change) * (fee + slip)
                trades += 1
        end = fill.iloc[d + 1].to_numpy()
        value = cash + (units * end).sum()
        rows.append((value, (units * end).sum() / value, trades))
    return pd.DataFrame(rows, fill.index[last:len(fill) - 1], columns=["value", "crypto", "trades"])


def stats(v):
    r = v.pct_change().fillna(v.iloc[0] - 1)
    years = v.groupby(v.index.year).last()
    y = (years / years.shift(fill_value=1.0) - 1).round(3)
    return dict(rocne=v.iloc[-1] ** (365.25 / len(v)) - 1, sharpe=r.mean() / r.std() * 365 ** .5, propad=(1 - v / np.maximum(v.cummax(), 1)).max(), celkem=v.iloc[-1] - 1, **{str(k): q for k, q in y.items()})


def hold(fill, first, share=.5):
    f = fill[first:]
    return (1 - 2 * share) + share * (f.iloc[1:] / f.iloc[0]).sum(axis=1).set_axis(f.index[:-1])


def main():
    opened = "--open" in sys.argv
    if opened and not Path("plan107-nova.json").exists():
        raise SystemExit("Nejdřív zmrazit pravidla do plan107-nova.json.")
    close, fill = data("full" if opened else "dev")
    first = "2025-01-01" if opened else "2018-04-01"
    base, rows = Rules(), []
    for name, r in (("hlavní", base), ("jen 20 a 50 dní", replace(base, lengths=(20, 50))), ("jen 100 a 200 dní", replace(base, lengths=(100, 200))), ("kolísání 30 %", replace(base, vol=.30))):
        goal = target(close, r).fillna(0)
        for label, fee in (("Binance 0,10 %", .001), ("Kraken 0,40 %", .004)):
            e = account(fill, goal, r, fee, .0005, first)
            rows.append(dict(varianta=name, poplatek=label, **stats(e.value), vkryptu=e.crypto.mean(), obchodu_rocne=e.trades.sum() / len(e) * 365))
    for name, share in (("držení BTC a ETH půl na půl", .5),):
        rows.append(dict(varianta=name, poplatek="", **stats(hold(fill, first, share)), vkryptu=1.0, obchodu_rocne=0))
    with pd.option_context("display.width", 250, "display.max_columns", 30):
        print(pd.DataFrame(rows).round(3).to_string(index=False))


if __name__ == "__main__":
    main()
