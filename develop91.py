"""Porovnání variant pokusu 91. Čte výhradně vývojový soubor do 31. 12. 2024."""
import sys
from dataclasses import replace
import numpy as np
import pandas as pd
import trend91 as t

FULL = t.Rules()
FAST = replace(FULL, lookbacks=(5, 10, 20, 30))
SLOW = replace(FULL, lookbacks=(60, 90, 150, 250, 360))
VARIANTS = {
    "zaklad": FULL,
    "rychle": FAST,
    "pomale": SLOW,
    "stredni": replace(FULL, lookbacks=(10, 20, 30, 60, 90)),
    "kos10": replace(FULL, count=10),
    "kos30": replace(FULL, count=30),
    "kos40": replace(FULL, count=40),
    "btc": replace(FULL, gate="btc"),
    "rychle-btc": replace(FAST, gate="btc"),
    "vol40": replace(FULL, target=0.4),
    "vol90": replace(FULL, target=0.9),
}


def bitcoin(cube, names, start, stop=None):
    d = t.daily(cube[:, [names.index("BTC")]])
    s = pd.Series(d["close"][:, 0], t.START + pd.to_timedelta(np.arange(len(d["close"])) + 1, "D"))
    s = s[start:stop].astype(float)
    return (s.iloc[-1] / s.iloc[0]) ** (365.25 / (s.index[-1] - s.index[0]).days) - 1, (1 - s / s.cummax()).max()


if __name__ == "__main__":
    names, cube = t.load("USDT", "dev")
    d = t.daily(cube)
    btc = bitcoin(cube, names, "2019-01-01")
    print("BTC", [round(x, 3) for x in btc])
    rows = []
    for label, rules in VARIANTS.items():
        w, votes, member = t.weights(d, rules, names)
        for market in t.MARKETS:
            r = t.run(w, d, cube, names, market)
            rows.append(dict(var=label, market=market.label, **t.stats(r), **t.yearly(r)))
    x = pd.DataFrame(rows)
    x.to_csv(t.ROOT / "develop.csv", index=False)
    pd.set_option("display.width", 250, "display.max_columns", 40, "display.max_rows", 100)
    print(x.round(3).to_string(index=False))
