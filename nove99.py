"""Pokusy 98 a 99: krátké pozice v nově zalistovaných kontraktech se zajištěním v koši 60 měn. Pravidla v PLAN98.md a PLAN99.md.

    python nove99.py            složka a složení na letech 2021 až 2024
    python nove99.py --open     jediný výpočet ledna 2025 až listopadu 2026

Rozhoduje se v 0 UTC, plní průměrem následující hodiny. Začátek kontraktu je první svíčka v archivu.
"""
import argparse, json
import numpy as np
import pandas as pd
import cross93 as x
import grid96 as g
import lab95 as l
import trend91 as t

FIRST, LAST, CAP, GROSS, FLOOR, STOP, SHARE = 3, 45, .02, .30, 5e6, 2.0, 2 / 3


class Data:
    """Denní údaje známé v okamžiku rozhodnutí. Řádek k je k-tá půlnoc od g.SINCE."""

    def __init__(self, grid):
        lab, bars, names = grid.lab, grid.bars, grid.names
        self.names, n = names, grid.hours // 24
        shift, m = int((g.SINCE - t.START) / pd.Timedelta(hours=1)), len(names)
        cols, cube = t.load("PERP", lab.label)
        old = np.array([np.isfinite(np.asarray(cube[:shift, cols.index(a), t.C])).any() for a in names])
        close, quote = (np.asarray(bars[:n * 24, :, k], np.float32) for k in (t.C, t.Q))
        has = np.isfinite(close)
        birth = np.where(has.any(0) & ~old, has.argmax(0), 10 ** 9)
        self.whole = np.arange(n)[:, None] - np.where(birth < 10 ** 9, -(-birth // 24), 10 ** 6)      # celé dny od zalistování
        h = np.arange(n) * 24
        seen = np.maximum.accumulate(np.where(has, np.arange(n * 24, dtype=np.int32)[:, None], -1), 0)
        self.idle = h[:, None] - 1 - np.vstack([np.full((1, m), -10 ** 6), seen[h[1:] - 1]])          # hodin od poslední svíčky
        self.turn = np.vstack([np.zeros((1, m)), np.nansum(quote.reshape(n, 24, m), 1)[:-1]])
        full = pd.DataFrame(close).ffill().to_numpy()
        self.last = np.vstack([np.full((1, m), np.nan), full[h[1:] - 1]]).astype(float)
        self.fill = np.where(np.isfinite(grid.fill[h]), grid.fill[h], self.last)
        self.spot = np.zeros((n, m), bool)
        for q in ("USDT", "USDC"):
            cols, cube = t.load(q, lab.label)
            for j, a in enumerate(names):
                if a in cols:
                    c = np.isfinite(np.asarray(cube[shift - 24:shift - 24 + n * 24, cols.index(a), t.C]))
                    self.spot[:len(c) // 24, j] |= c[:len(c) // 24 * 24].reshape(-1, 24).any(1)
        day = lab.p.index.get_indexer(grid.at(24)[:n])
        self.basket = np.zeros((n, m), bool)
        self.basket[day >= 0, :lab.ok[60].shape[1]] = lab.ok[60][day[day >= 0]]
        with np.errstate(all="ignore"):
            r = pd.DataFrame(np.log(pd.DataFrame(self.last).where(self.idle < 72))).diff()
        mean = r.where(pd.DataFrame(self.basket).shift(1, fill_value=False)).mean(axis=1)
        b = r.rolling(60, min_periods=30).cov(mean).div(mean.rolling(60, min_periods=30).var(), axis=0)
        self.beta = (.5 + .5 * b).clip(0, 2.5).fillna(1.0).to_numpy()


def component(d, skip=()):
    """Váhy složky, označení obchodů s dvojnásobným skluzem a seznam obchodů."""
    n, m = d.last.shape
    short, hedge, held, share = np.zeros((n, m)), np.zeros((n, m)), np.zeros((n, m), bool), {}
    live, events, done = {}, [], np.isin(d.names, list(skip))
    for k in range(1, n):
        fresh = d.idle[k] < 3
        for j in list(live):
            gone, dear, over = d.idle[k, j] >= 96, fresh[j] and d.last[k, j] >= STOP * live[j][1], fresh[j] and d.whole[k, j] >= LAST
            if gone or dear or over:
                a, price = live.pop(j)
                events.append((d.names[j], a, k, "zrušen" if gone else "růst" if dear else "konec"))
        for j in np.flatnonzero(~done & fresh & (d.whole[k] >= FIRST) & (d.whole[k] < LAST) & (d.turn[k] > FLOOR) & d.spot[k]):
            done[j], live[j] = True, (k, d.fill[k, j])
        on, basket = np.array(sorted(live), int), d.basket[k].copy()
        basket[on] = False
        if not len(on) or basket.sum() < 10:
            continue
        b = d.beta[k, on] / d.beta[k, basket].mean()
        u = min(CAP, GROSS / (len(on) + b.sum()))
        size = np.where(fresh[on], u, np.where(short[k - 1, on] < 0, -short[k - 1, on], u))
        short[k, on], held[k, on] = -size, True
        hedge[k, basket] = min((size * b).sum(), GROSS - size.sum()) / basket.sum()
        share[k] = dict(zip(on, size * b / (size * b).sum()))
    events += [(d.names[j], a, n, "drží se") for j, (a, _) in live.items()]
    return dict(w=short + hedge, short=short, hedge=hedge, share=share, heavy=held | np.vstack([np.zeros((1, m), bool), held[:-1]]), events=events)


def together(base, comp, share=SHARE):
    """Verze 94 a podíl složky. Verze 94 ustoupí, jen kdyby součet hrubých expozic přesáhl 1."""
    extra = comp["w"] * share
    s = np.minimum(1, (1 - np.abs(extra).sum(1)) / np.maximum(np.abs(base).sum(1), 1e-9))
    return s[:, None] * base + extra


def young(p, day, born, turnover, prices, state):
    """Živé rozhodnutí složky nad tabulkami bota. Mění `state` ({"held": {kontrakt: vstupní cena}, "done": [...]}) a vrací váhy ve sloupcích p.symbols.

    Stejná pravidla jako `component`. Vstupní cenou je cena v okamžiku rozhodnutí."""
    import neutral94 as v
    ok = p.universe(60, 30, 5e6)
    beta, last, fresh, allowed = v.betas(p.close, ok)[-1], p.close[-1], p.d["fresh"][-1], p.crypto[-1]
    at = {s: j for j, s in enumerate(p.symbols)}
    whole = {s: (day + (born[s] % -86_400_000) - born[s]) // 86_400_000 for s in p.symbols if s in born}     # celé dny UTC od první svíčky
    held = state.setdefault("held", {})
    done = set(state.setdefault("done", []))
    for s in list(held):
        if s not in at or whole.get(s, LAST) >= LAST or last[at[s]] >= STOP * held[s]:
            del held[s]
    for s, days in whole.items():
        if s not in done and FIRST <= days < LAST and turnover.get(s, 0) > FLOOR and fresh[at[s]] and allowed[at[s]] and prices.get(s, 0) > 0:
            held[s] = prices[s]
            done.add(s)
    state["done"] = sorted(s for s in done if whole.get(s, 0) < 2 * LAST or s in held)
    w, on, basket = np.zeros(len(at)), np.array(sorted(at[s] for s in held), int), ok[-1].copy()
    basket[on] = False
    if len(on) and basket.sum() >= 10:
        b = beta[on] / beta[basket].mean()
        u = min(CAP, GROSS / (len(on) + b.sum()))
        w[on] = -u
        w[basket] = min((u * b).sum(), GROSS - u * len(on)) / basket.sum()
    return w


def profits(d, grid, comp, first):
    """Hrubý příspěvek každé mince včetně jejího podílu na zajištění a financování, od dne `first`."""
    n = len(d.last)
    h = np.arange(n) * 24
    ret = np.nan_to_num(np.vstack([d.fill[1:] / d.fill[:-1] - 1, np.zeros((1, d.fill.shape[1]))]))
    pay = np.vstack([grid.paid[h[1:] + 1] - grid.paid[h[:-1] + 1], np.zeros((1, d.fill.shape[1]))])
    out, start = {}, int((pd.Timestamp(first) - g.SINCE).days)
    for k in range(start, n - 1):
        side = (comp["hedge"][k] * (ret[k] - pay[k])).sum()
        for j, q in comp["share"].get(k, {}).items():
            out[d.names[j]] = out.get(d.names[j], 0) + comp["short"][k, j] * (ret[k, j] - pay[k, j]) + q * side
    return pd.Series(out, dtype=float).sort_values(ascending=False)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--open", action="store_true")
    a = a.parse_args()
    label, first = ("full", "2025-01-01") if a.open else ("dev", "2021-01-02")
    if a.open and not (t.ROOT.parents[1] / "plan99-nova.json").exists():
        raise SystemExit("Nejdřív zmrazit pravidla do plan99-nova.json.")
    grid = g.Grid(l.Lab(label), wide=True)
    d, base = Data(grid), grid.spread(grid.lab.base, 24)
    comp = component(d)
    start = int((pd.Timestamp(first) - g.SINCE).days)
    ev = pd.DataFrame(comp["events"], columns=["mince", "od", "do", "proc"])
    ev = ev[ev["do"] > start]
    print("obchodů", len(ev), ev.proc.value_counts().to_dict(), "| vstupy po letech", (g.SINCE + pd.to_timedelta(ev.od, "D")).dt.year.value_counts().sort_index().to_dict())
    gain = profits(d, grid, comp, first)
    print("nejlepší", gain.head(5).round(4).to_dict(), "nejhorší", gain.tail(3).round(4).to_dict(), "| ziskových", round((gain > 0).mean(), 2))
    without, m = component(d, gain.index[:5]), grid.market()
    for name, c in (("složka", comp), ("složka bez pěti nejlepších", without)):
        for k in x.MARKETS:
            e = grid.evaluate(c["w"], k, 24, first, c["heavy"])
            z = m.reindex(e.index).fillna(0)
            beta = np.linalg.lstsq(np.stack([np.ones(len(z)), z], 1), e.net, rcond=None)[0][1]
            print(f"{name:28s} {k.label:6s} ročně {(1 + e.net).prod() ** (365.25 / len(e)) - 1:+.4f} Sharpe {e.net.mean() / e.net.std() * 365 ** .5:.2f} beta {beta:+.4f}",
                  {int(y): round(float(v.sum()), 4) for y, v in e.net.groupby(e.index.year)}, "náhoda", round(l.chance(e.net), 3))
    if a.open:
        y = grid.measure(together(base, comp), 24, first, heavy=comp["heavy"])
        y.to_csv(l.LAB / "nove99-full.csv", index=False)
    else:
        y = grid.trial("N", "dve-tretiny", together(base, comp), "94 a dvě třetiny složky nových kontraktů", 24, comp["heavy"])
    print(y.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
