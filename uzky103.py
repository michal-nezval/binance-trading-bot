"""Pokus 103: bot pro užší výběr mincí dostupných na Krakenu. Pravidla v PLAN103.md.

    python uzky103.py            roky 2022 až 2024
    python uzky103.py --open     jediný výpočet let 2025 a 2026 po zmrazení
"""
import pickle, sys
from pathlib import Path
import numpy as np
import pandas as pd
import cross93 as x
import kraken102 as k
import lab95 as l
import model93 as m
import neutral94 as v
import spolecne97 as sp

FLOOR = 1e5


def narrow(lab, use, first, stop):
    """Skóre varianty 2: společné stromy, pořadí příznaků i předpovědí jen uvnitř výběru `use`."""
    p, rows = lab.p, []
    for hour in sp.PHASES:
        q = sp.Phase("full", hour, p.names)
        rows.append((q.index, sp.table(q, v.COUNTS)))
        print("fáze", hour, flush=True)
    r = m.ranks(p, x.features(p), use)
    z = m.table(r, use, m.state(p, lab.ok[100]))
    n = lambda a: x.rank(np.where(use, a, np.nan), use)
    cuts, parts = list(pd.date_range(first, stop, freq="3MS")), []
    if cuts[-1] < pd.Timestamp(stop):
        cuts.append(pd.Timestamp(stop))
    for hold in sp.HOLDS:
        out = np.full(use.shape, np.nan)
        for a, b in zip(cuts[:-1], cuts[1:]):
            now = np.flatnonzero((p.index >= a) & (p.index < b))
            g = sp.fit(rows, a, hold)
            out[now] = np.where(use[now], g.predict(z[now].reshape(-1, z.shape[-1]), num_threads=2).reshape(use[now].shape), np.nan)
        parts.append(n(out))
        print("výhled", hold, flush=True)
    return n(n(m.fixed(r)) + n(np.mean(parts, 0)))


def show(name, e, base=None):
    c = (1 + e.net).cumprod()
    text = f"{name:22s} ročně {c.iloc[-1] ** (365.25 / len(e)) - 1:+.3f} Sharpe {e.net.mean() / e.net.std() * 365 ** .5:.2f} propad {(1 - c / c.cummax()).max():.3f} obrat {e.turnover.mean():.3f} roky " + str({int(y): round(float((1 + g).prod() - 1), 3) for y, g in e.net.groupby(e.index.year)})
    if base is not None:
        d = l.compare(e.net, base.net)
        text += " | proti 94: " + str({a: round(float(b), 3) for a, b in d.items()})
    print(text, flush=True)


def main():
    opened = "--open" in sys.argv
    if opened and not Path("plan103-nova.json").exists():
        raise SystemExit("Nejdřív zmrazit pravidla do plan103-nova.json.")
    first, stop = ("2025-01-01", "2026-12-02") if opened else ("2022-04-01", "2025-01-01")
    a = k.market()
    lab, index, row = a["lab"], a["index"], a["row"]
    use = np.zeros_like(lab.ok[100])
    use[row] = lab.ok[100][row] & a["alive"] & (a["med"] > FLOOR)
    s97, _ = pickle.loads((l.LAB / "spolecne97-full.pkl").read_bytes())
    part = {c: lab.ok[c] & use for c in v.COUNTS}
    wide = lambda s: v.weights([q[row] for q in s.values()], [part[c][row] for c in s], lab.sigma[row], lab.beta[row])
    file = l.LAB / f"uzky103-{'open' if opened else 'dev'}.npz"
    if not file.exists():
        np.savez_compressed(file, s=narrow(lab, use, first, stop))
    mine = np.load(file)["s"]
    sets = {"94 na Krakenu": wide(lab.s), "1 společné": wide(s97), "2 vlastní pořadí": v.weights([mine[row]], [use[row]], lab.sigma[row], lab.beta[row])}
    for label, times in (("naměřené náklady", 1), ("dvojnásobné", 2)):
        print(label)
        base = None
        for name, w in sets.items():
            e = pd.DataFrame(k.account(w, a["price"], a["pay"], .0005, a["slip"] * times), index).iloc[:-2]
            e["net"] = e["gross"] + e.fund - e.cost
            e = e["2022-04-22" if not opened else first:][:pd.Timestamp(stop) - pd.Timedelta(days=1)]
            show(name, e, base)
            base = e if base is None else base


if __name__ == "__main__":
    main()
