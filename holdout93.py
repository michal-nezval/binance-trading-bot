"""Pokus 93: zmrazené skóre, kontrola příčinnosti a jednorázové vyhodnocení (--open)."""
import argparse, json
import numpy as np
import pandas as pd
import cross93 as x
import hourly91 as h
import model93 as m
import trend91 as t
from holdout92 import bootstrap


def frozen():
    return json.loads((t.ROOT.parents[1] / "plan93.json").read_text(encoding="utf-8"))["hlavni"]


def scores(p, plan, first="2021-01-01", parts=False):
    ok = p.universe(plan["count"], plan["age"], plan["floor"])
    r = m.ranks(p, x.features(p), ok)
    n = lambda v: x.rank(np.where(ok, v, np.nan), ok)
    a = n(m.fixed(r))
    b = m.blend(p, r, ok, first, plan["context"], tuple(plan["holds"]))
    s = n(a + b)
    return (s, ok, a, b) if parts else (s, ok)


def causal(cut="2023-02-10"):
    """Skóre i váhy do dne `cut` se nesmí změnit, když budoucí data neexistují."""
    plan = frozen()
    full = x.Panel("dev")
    part = x.Panel("dev")
    k = int(np.searchsorted(part.index, pd.Timestamp(cut))) + 1
    part.n, part.index = k, part.index[:k]
    part.d = {a: b[:k] for a, b in part.d.items()}
    for a in ("liquid", "age", "fund", "close"):
        setattr(part, a, getattr(part, a)[:k])
    part.cube = part.cube[:k * 24]
    paid = np.zeros_like(part.fund)
    paid[:-2] = full.next[:k - 2]
    part.next = paid
    s1, ok1 = scores(full, plan, "2022-07-01")
    s2, ok2 = scores(part, plan, "2022-07-01")
    w1, w2 = (x.portfolio(s, ok, p.sigma(), plan["smooth"]) for s, ok, p in ((s1, ok1, full), (s2, ok2, part)))
    print("největší rozdíl vah", np.abs(w1[:k] - w2).max(), "skóre", np.abs(s1[:k] - s2).max())


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--open", action="store_true")
    a.add_argument("--causal", action="store_true")
    a = a.parse_args()
    if a.causal:
        return causal()
    label, start = ("full", "2025-01-01") if a.open else ("dev", "2024-01-01")
    out = t.ROOT / ("holdout93" if a.open else "rehearsal93")
    out.mkdir(exist_ok=True)
    plan = frozen()
    p = x.Panel(label)
    s, ok, fix, trees = scores(p, plan, "2024-01-01" if not a.open else "2021-01-01", True)
    rows, ci = [], {}
    for name, v in (("hlavni", s), ("jen-pevna", fix), ("jen-stromy", trees)):
        w = x.portfolio(v, ok, p.sigma(), plan["smooth"], plan["gross"], plan["cap"])
        for mk in x.MARKETS:
            e = x.evaluate(p, w, mk, start)
            rows.append(dict(var=name, market=mk.label, **x.stats(e), long=e.long.sum(), short=e.short.sum(), obchodu=e.trades.mean(),
                             mplus=(e.net.groupby(e.index.to_period("M")).sum() > 0).mean()))
            ci[f"{name}-{mk.label}"] = bootstrap(e.net)
            e.to_csv(out / f"{name}-{mk.label}.csv")
        if name == "hlavni":
            np.savez_compressed(out / "weights.npz", w=w[p.index >= start].astype("f4"), index=p.index[p.index >= start].asi8, names=p.names)
    pd.DataFrame(rows).to_csv(out / "summary.csv", index=False)
    (out / "bootstrap.json").write_text(json.dumps(ci, indent=1))
    h.show(pd.DataFrame(rows))
    for k, v in ci.items():
        print(k, v)


if __name__ == "__main__":
    main()
