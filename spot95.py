"""Nezávislá zkouška síly měn na spotu z let 2018 až 2020, které projekt pro výběr mezi měnami nikdy nepoužil.

Pravidla předem: přesně část pevné kombinace verze 94 bez financování (síla 7, 14 a 30 dní), stejné váhy, vyhlazení a neutralita.
Koš 20 a 40 nejobchodovanějších měn s obratem nad 1 milion USDT, stáří 30 dní. Spot nejde prodat nakrátko, měří se tedy signál, ne obchod.
Úspěch: kladný výnos před náklady v součtu a alespoň ve dvou ze tří let.
"""
import numpy as np
import pandas as pd
import cross93 as x
import neutral94 as v
import trend91 as t
from holdout92 import bootstrap
from panel91 import tradable


def panel(start="2017-10-01", end="2021-01-01"):
    names, cube = t.load("USDT", "dev")
    a, b = (int((pd.Timestamp(k) - t.START).days) for k in (start, end))
    use = [i for i, n in enumerate(names) if tradable(n)]
    p = x.Panel.__new__(x.Panel)
    part = np.asarray(cube[:b * 24][:, use])
    seen = ~np.isnan(part[..., t.C]).all(0)
    part = part[:, seen]
    p.names, p.n, p.crypto, p.exec, p.cube = [names[i] for i, k in zip(use, seen) if k], b, None, {}, part
    p.d = t.daily(part)
    p.index = t.START + pd.to_timedelta(np.arange(b) + 1, "D")
    p.liquid, p.age = t.rolling_median(p.d["quote"], 30), t.ages(p.d["close"], 3)
    p.fund = p.next = np.zeros_like(p.d["close"], float)
    p.close = pd.DataFrame(p.d["close"].astype(float)).ffill(limit=2).to_numpy()
    return p


def main():
    p = panel()
    f, sigma = x.features(p), p.sigma()
    forward = np.full_like(p.close, np.nan)
    price = p.price(0)
    forward[:-1] = price[1:] / price[:-1] - 1
    for count in (20, 40):
        ok = p.universe(count, 30, 1e6)
        parts = {k: x.rank(f[k], ok) for k in ("sila7", "sila14", "sila30")}
        s = x.rank(np.where(ok, np.mean(list(parts.values()), 0), np.nan), ok)
        w = v.weights([s], [ok], sigma, v.betas(p.close, ok))
        e = x.evaluate(p, w, x.NORMAL, "2018-01-02")
        g, ic = e["gross"], pd.Series([pd.Series(s[d][ok[d]]).corr(pd.Series(forward[d][ok[d]]), "spearman") if ok[d].sum() > 9 else np.nan for d in range(p.n)], p.index)["2018-01-02":]
        print("koš", count, "měn denně", ok[p.index >= "2018-01-02"].sum(1).mean().round(1), "| hrubě ročně", round(g.mean() * 365, 3), "Sharpe", round(g.mean() / g.std() * 365 ** .5, 2), "čistě", round(e.net.mean() * 365, 3),
              "| roky hrubě", g.groupby(g.index.year).sum().round(3).to_dict(), "| pořadová korelace", ic.groupby(ic.index.year).mean().round(4).to_dict(), "| kladně", bootstrap(g)[3])


if __name__ == "__main__":
    main()
