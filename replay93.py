"""Nezávislé přehrání pokusu 93 jako účtu: kusy, minimální pokyn, 1 % obratu hodiny, platby financování po hodinách."""
import sys
import numpy as np
import pandas as pd
import cross93 as x
import holdout93 as z
import hourly91 as h
import trend91 as t
import trend92 as r

WIDE = t.replace(r.MARKETS[0], label="skluz15", slip=.0015)
BAND, MINIMUM = .001, 10.0     # provozní hranice živého bota: změna aspoň 0,1 % účtu a 10 USDT


def weights(crypto=False):
    out = t.ROOT / ("weights93c.npz" if crypto else "weights93.npz")
    if out.exists():
        a = np.load(out, allow_pickle=True)
        return a["w"], list(a["names"])
    p, plan = x.Panel("full"), z.frozen()
    s, ok = z.scores(p, plan)
    w = x.portfolio(s, ok, p.sigma(), plan["smooth"], plan["gross"], plan["cap"])
    np.savez_compressed(out, w=w.astype("f4"), names=np.array(p.names, object))
    return w, p.names


def hourly(w, names, q):
    n, m = q.hours, len(q.names)
    big, act = np.zeros((n + 48, m)), np.zeros((n, m), bool)
    at = [names.index(a) if a in names else -1 for a in q.names]
    v = np.where(np.array(at) >= 0, w[:, at], 0)
    for d, row in enumerate(v):
        big[24 * (d + 1):24 * (d + 2)] = row
    act[24::24] = True
    return big[:n], act


if __name__ == "__main__":
    crypto = "--crypto" in sys.argv
    tag = "94" if "--94" in sys.argv else "93c" if crypto else "93"
    if tag == "94":                                         # váhy uloží neutral94.py --open
        a = np.load(t.ROOT / "weights94.npz", allow_pickle=True)
        w, names = a["w"], list(a["names"])
    else:
        w, names = weights(crypto)
    q = r.Panel("full", keep=150)
    missing = sorted(set(names) - set(q.names))
    lost = float(np.abs(w[:, [names.index(a) for a in missing]]).sum() / np.abs(w).sum())
    big, act = hourly(w, names, q)
    plan = h.Plan(band=BAND)
    rows = []
    for start, stop in (("2021-01-02", "2025-01-01"), ("2025-01-01", "2026-12-01"), ("2026-01-01", "2026-12-01")):
        for cash in (10_000.0, 100_000.0):
            for m in r.MARKETS + (WIDE,) if cash == 10_000 else r.MARKETS[:1]:
                e = r.simulate(q, big, act, plan, m, start, cash, MINIMUM)[:stop]
                e.to_csv(t.ROOT / f"replay{tag}-{start[:4]}-{int(cash)}-{m.label}.csv")
                rows.append(dict(od=start, ucet=int(cash), market=m.label, celkem=e.equity.iloc[-1] / cash - 1, **r.stats(e)))
    print("mimo panel přehrání", missing[:10], "podíl vah", round(lost, 5), "za rok 2026", round(float(np.abs(w[-330:, [names.index(a) for a in missing]]).sum() / np.abs(w[-330:]).sum()), 5))
    h.show(pd.DataFrame(rows).drop(columns=["long", "short"]))
    last = pd.Series(np.abs(w[-30:]).mean(0), names).sort_values(ascending=False)
    print("koš listopad 2026:", " ".join(last[last > 0].index[:75]))
