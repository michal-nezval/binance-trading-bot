"""Složení zmrazených částí 93 (průřez) a 92 A (trend na obě strany). Váha trendu je z vývoje, ne z kontrolního období."""
import json
import numpy as np
import pandas as pd
import cross93 as x
import holdout93 as z
import hourly91 as h
import trend91 as t
import trend92 as r
from holdout92 import bootstrap, summary


def parts():
    """Denní výnosy obou částí 2021 až 11/2026 ve třech scénářích, s mezipamětí."""
    out = t.ROOT / "combine93.pkl"
    if out.exists():
        return pd.read_pickle(out)
    p = x.Panel("full")
    plan = z.frozen()
    s, ok = z.scores(p, plan)
    w = x.portfolio(s, ok, p.sigma(), plan["smooth"], plan["gross"], plan["cap"])
    res = {f"prurez-{m.label}": x.evaluate(p, w, m, "2021-01-02").net for m in x.MARKETS}
    q, tp = r.Panel("full"), h.frozen()
    tw, act = r.targets(q, tp)
    for m in r.MARKETS:
        e = r.simulate(q, tw, act, tp, m, "2021-01-01").equity
        e = e[e.index.hour == 0]
        res[f"trend-{m.label}"] = (e.shift(-1) / e - 1).dropna()      # stejné značení dne jako u průřezu: od času indexu dál
    res = pd.DataFrame(res).dropna()
    res.to_pickle(out)
    return res


if __name__ == "__main__":
    d = parts()
    dev, hold = d[:"2024-12-31"], d["2025-01-01":]
    print("korelace vývoj", round(dev["prurez-normal"].corr(dev["trend-normal"]), 3), "kontrola", round(hold["prurez-normal"].corr(hold["trend-normal"]), 3))
    k = dev["prurez-normal"].std() / dev["trend-normal"].std()
    print("váha trendu pro stejné kolísání ve vývoji", round(k, 3))
    rows = []
    for label, part in (("vyvoj", dev), ("kontrola", hold)):
        for m in ("normal", "worse", "late"):
            for name, y in (("prurez", part[f"prurez-{m}"]), ("trend", part[f"trend-{m}"]), ("prurez+0.5trend", part[f"prurez-{m}"] + .5 * part[f"trend-{m}"])):
                s = summary(y)
                years = {a: s.pop(a) for a in list(s) if a.isdigit()}
                rows.append(dict(obdobi=label, market=m, cast=name, **s, **years))
    h.show(pd.DataFrame(rows))
    for m in ("normal", "worse", "late"):
        print(m, "interval kontrola", bootstrap(hold[f"prurez-{m}"] + .5 * hold[f"trend-{m}"]))
    both = hold["prurez-normal"] + .5 * hold["trend-normal"]
    print(pd.DataFrame({c: y.groupby(y.index.to_period("Q")).sum() for c, y in (("prurez", hold["prurez-normal"]), ("trend", hold["trend-normal"]), ("celek", both))}).round(3).T.to_string())
