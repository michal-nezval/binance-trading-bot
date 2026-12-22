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
            q, year = x.stats(e["2025-01-01":]), lambda y: (1 + e.net[y]).prod() - 1
            rows.append(dict(var=name, market=m.label, rocne=q["cagr"], dd=q["dd"], y2025=year("2025"), y2026=year("2026"), vyvoj=x.stats(e[:"2024-12-31"])["cagr"]))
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
    h.show(pd.DataFrame(rows))
    # Srovnatelná náhoda: stejné hodnoty skóre každý den, přidělené podle pomalu se měnícího náhodného pořadí.
    first = int(np.flatnonzero(p.index >= "2024-10-01")[0])
    lucky = []
    for k in range(150):
        key, noise = rng.normal(size=len(p.names)), .95
        order = np.zeros((p.n, len(p.names)))
        for d in range(first, p.n):
            key = noise * key + (1 - noise ** 2) ** .5 * rng.normal(size=len(key))
            order[d] = key
        scores = []
        for c in v.COUNTS:
            a = np.zeros_like(s[c])
            for d in range(first, p.n):
                t = np.flatnonzero(ok[c][d])
                a[d, t[np.argsort(order[d, t])]] = np.sort(s[c][d, t])
            scores.append(a[first:])
        w = np.zeros((p.n, len(p.names)))
        w[first:] = v.weights(scores, [ok[c][first:] for c in v.COUNTS], sig[first:], b[first:])
        e = x.evaluate(p, w, x.NORMAL, "2025-01-01")
        lucky.append((x.stats(e)["cagr"], (1 + e.net["2026"]).prod() - 1, np.abs(w[first + 90:]).sum(1).mean(), e.turnover.mean()))
    a = np.array(lucky)
    print("náhoda ročně: průměr", a[:, 0].mean().round(3), "5-95 %", np.quantile(a[:, 0], [.05, .95]).round(3), "nejlepší", a[:, 0].max().round(3), "| 2026: průměr", a[:, 1].mean().round(3), "nejlepší", a[:, 1].max().round(3),
          "| lepší než bot: oba roky", (a[:, 0] >= rows[0]["rocne"]).mean().round(3), "rok 2026", (a[:, 1] >= rows[0]["y2026"]).mean().round(3), "| expozice", a[:, 2].mean().round(2), "obrat", a[:, 3].mean().round(3))
