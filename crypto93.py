"""Pokus 93 po opravě koše na skutečné kryptoměny. Kontrolní období už bylo otevřené, výsledek proto není nezávislý důkaz."""
import json
import numpy as np
import pandas as pd
import cross93 as x
import holdout93 as z
import hourly91 as h
import trend91 as t
from holdout92 import bootstrap


def build():
    out = t.ROOT / "crypto93.npz"
    p, plan = x.Panel("full").only_crypto("full"), z.frozen()
    if out.exists():
        a = np.load(out, allow_pickle=True)
        return p, a["s"], a["ok"], a["fix"], a["trees"]
    s, ok, fix, trees = z.scores(p, plan, parts=True)
    np.savez_compressed(out, s=s.astype("f4"), ok=ok, fix=fix.astype("f4"), trees=trees.astype("f4"))
    return p, s, ok, fix, trees


if __name__ == "__main__":
    p, s, ok, fix, trees = build()
    plan = z.frozen()
    rows = []
    for name, v in (("hlavni", s), ("jen-pevna", fix), ("jen-stromy", trees)):
        w = x.portfolio(v, ok, p.sigma(), plan["smooth"], plan["gross"], plan["cap"])
        for m in x.MARKETS:
            e = x.evaluate(p, w, m, "2021-01-02")
            for label, q in (("vyvoj", e[:"2024-12-31"]), ("kontrola", e["2025-01-01":])):
                rows.append(dict(obdobi=label, var=name, market=m.label, **x.stats(q), b=bootstrap(q.net, 2000)[3]))
        if name == "hlavni":
            np.savez_compressed(t.ROOT / "weights93c.npz", w=w.astype("f4"), names=np.array(p.names, object))
            e = x.evaluate(p, w, x.NORMAL, "2025-01-01").net
            print(e.groupby(e.index.to_period("Q")).sum().round(3).to_dict())
    y = pd.DataFrame(rows)
    y.to_csv(t.ROOT / "crypto93.csv", index=False)
    h.show(y.sort_values(["obdobi", "var"]))
    print("měn v koši", {int(k): int(ok[p.index.year == k].sum(1).mean()) for k in range(2020, 2027)})
