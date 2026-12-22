"""Citlivost opraveného pokusu 93: vynechání mincí, velikost koše, jiná hodina, příspěvky mincí."""
import numpy as np
import pandas as pd
import crypto93 as k
import cross93 as x
import holdout93 as z
import hourly91 as h

if __name__ == "__main__":
    p, s, ok, fix, trees = k.build()
    plan = z.frozen()
    price = p.price(0)
    ret = np.nan_to_num(price[1:] / price[:-1] - 1)
    w = x.portfolio(s, ok, p.sigma(), plan["smooth"])
    hold = p.index[:-1] >= "2025-01-01"
    gain = pd.Series((w[:-1] * ret - w[:-1] * p.next[:-1])[hold].sum(0), p.names).sort_values()
    print("nejhorší", gain.head(5).round(3).to_dict(), "\\nnejlepší", gain.tail(8).round(3).to_dict(), "součet", round(gain.sum(), 3), "kladných", int((gain > 0).sum()), "záporných", int((gain < 0).sum()))
    rows = []
    def add(name, w):
        e = x.evaluate(p, w, x.NORMAL, "2021-01-02")
        for label, q in (("vyvoj", e[:"2024-12-31"]), ("kontrola", e["2025-01-01":])):
            rows.append(dict(obdobi=label, var=name, **x.stats(q)))
    add("zaklad", w)
    best = list(gain.tail(10).index)
    cut = ok.copy(); cut[:, [p.names.index(a) for a in best]] = False
    add("bez 10 nejlepších mincí", x.portfolio(x.rank(np.where(cut, s, np.nan), cut), cut, p.sigma(), plan["smooth"]))
    rng = np.random.default_rng(93)
    for i in range(4):
        half = ok & (rng.random(len(p.names)) < .5)
        add(f"náhodná polovina {i}", x.portfolio(x.rank(np.where(half, s, np.nan), half), half, p.sigma(), plan["smooth"]))
    for v in (.1, .4):
        add(f"vyhlazení {v}", x.portfolio(s, ok, p.sigma(), v))
    top = ok & ((-np.where(ok, p.liquid, 0)).argsort(1).argsort(1) < 30)
    add("30 nejobchodovanějších", x.portfolio(x.rank(np.where(top, s, np.nan), top), top, p.sigma(), plan["smooth"]))
    add("opačné skóre", x.portfolio(-s, ok, p.sigma(), plan["smooth"]))
    for i in range(3):
        perm = s.copy()
        for d in range(len(perm)):
            j = np.flatnonzero(ok[d]); perm[d, j] = perm[d, rng.permutation(j)]
        add(f"náhodné skóre {i}", x.portfolio(perm, ok, p.sigma(), plan["smooth"]))
    h.show(pd.DataFrame(rows).sort_values(["obdobi", "var"]))
