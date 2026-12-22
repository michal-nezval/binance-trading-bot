"""Citlivost pokusu 94: bez nejlepších mincí, bez jediné mince, náhodné poloviny, náhodné a obrácené pořadí. Nic se podle výsledků nevybírá."""
import numpy as np
import pandas as pd
import cross93 as x
import hourly91 as h
import neutral94 as v

if __name__ == "__main__":
    p, s, ok = v.build("full")
    sig, b, rows = p.sigma(), v.betas(p.close, ok[60]), []

    def add(name, keep=None, change=lambda a, o: a):
        masks = {c: o if keep is None else o & keep for c, o in ok.items()}
        scores = [change(x.rank(np.where(masks[c], s[c], np.nan), masks[c]), masks[c]) for c in v.COUNTS]
        w = v.weights(scores, [masks[c] for c in v.COUNTS], sig, b)
        for m in x.MARKETS[:2]:
            e = x.evaluate(p, w, m, "2021-01-02")
            q = x.stats(e["2025-01-01":])
            rows.append(dict(var=name, market=m.label, rocne=q["cagr"], dd=q["dd"], y2025=q["2025"], y2026=q["2026"], vyvoj=x.stats(e[:"2024-12-31"])["cagr"]))
        return w

    w = add("základ")
    price = p.price(0)
    r = np.nan_to_num(price[1:] / price[:-1] - 1)
    gain = pd.Series((w[:-1] * r - w[:-1] * p.next[:-1])[p.index[:-1] >= "2025-01-01"].sum(0), p.names).sort_values()
    print("nejlepší", gain.tail(5).round(3).to_dict(), "nejhorší", gain.head(3).round(3).to_dict(), "součet", gain.sum().round(3))
    drop = lambda names: ~np.isin(p.names, names)[None]
    add("bez 10 nejlepších mincí", drop(gain.index[-10:]))
    add("bez nejlepší mince", drop(gain.index[-1:]))
    rng = np.random.default_rng(94)
    for i in range(4):
        add(f"náhodná polovina {i}", (rng.random(len(p.names)) < .5)[None])
    add("obrácené pořadí", change=lambda a, o: -a)
    def shuffle(a, o):
        a = a.copy()
        for d in range(len(a)):
            j = np.flatnonzero(o[d]); a[d, j] = a[d, rng.permutation(j)]
        return a
    add("náhodné pořadí", change=shuffle)
    h.show(pd.DataFrame(rows))
