"""Pokus 109: jediné otevření let 2025 a 2026 pro signál z Coinbase. Pravidla jsou zmrazená v plan109-nova.json.

    python open109.py --zkouska [eu]   stejný výpočet na letech 2021 až 2024 pro Binance, s eu pro Kraken
    python open109.py --open           roky 2025 a 2026
"""
import json, pickle, sys
import numpy as np
import pandas as pd
import burzy109 as c
import grid96
import lab95 as l
import nova109 as n

FROZEN = c.ROOT / "plan109-nova.json"


def turnover(lab):
    """Denní obrat perpetualu v USDT z hodinových svíček. Na rozdíl od nova109.turnover existuje i pro roky 2025 a 2026."""
    bars = grid96.Grid(lab, wide=True).bars
    q = np.asarray(bars[:len(bars) // 24 * 24, :len(lab.p.names), 5], float).reshape(-1, 24, len(lab.p.names))
    a = pd.DataFrame(np.where(np.isfinite(q).any(1), np.nansum(q, 1), np.nan), pd.date_range(grid96.SINCE, periods=len(q)) + pd.Timedelta(days=1), lab.p.names)
    return a.reindex(lab.p.index).where(lambda v: v > 0)


def signal(lab, name):
    """Hlavní signál směru R z nova109.py. Navíc pojistka: den, kdy se cena na Coinbase liší od Binance o víc než 20 %, se bere jako jiná mince."""
    price, quote = n.exchange(lab, name)
    gap = (price / pd.DataFrame(lab.p.close, lab.p.index, lab.p.names) - 1).abs()
    old, n.turnover = n.turnover, turnover
    try:
        return n.clean(lab, n.surge(quote.where(~(gap > .2)) / turnover(lab)))
    finally:
        n.turnover = old


def fetch(names):
    """Coinbase do konce listopadu 2026. Dny do konce roku 2024 jsou v cbvse.json, od října 2024 se překrývají kvůli kontrole."""
    f = c.OUT / "cbvse-full.json"
    if not f.exists():
        from concurrent.futures import ThreadPoolExecutor
        first, last = c.FIRST, c.LAST
        c.FIRST, c.LAST = pd.Timestamp("2024-10-01", tz="UTC").to_pydatetime(), pd.Timestamp("2026-12-01", tz="UTC").to_pydatetime()
        coins = sorted(set(names) | {c.OTHER[a] for a in names if a in c.OTHER})
        with ThreadPoolExecutor(4) as pool:
            new = dict(zip(coins, pool.map(c.cbvse, coins)))
        c.FIRST, c.LAST = first, last
        old = n.table("cbvse")
        both = [(old[a][d], v) for a, x in new.items() for d, v in x.items() if d in old.get(a, {})]
        print("překryv s dřívějším stažením:", len(both), "dnů, odlišných", sum(tuple(q) != tuple(v) for q, v in both))
        f.write_text(json.dumps({a: old.get(a, {}) | new.get(a, {}) for a in set(old) | set(new)}))
    return "cbvse-full"


def mix(lab, scores, a):
    """Čtvrtina signálu a tři čtvrtiny skóre, stejně jako lab95.Lab.mix."""
    old, lab.s = lab.s, scores
    try:
        return lab.mix(a)
    finally:
        lab.s = old


def kraken(lab, a, first, last):
    """Účet 97EU se signálem a bez něj na cenách, financování a výběru Krakenu, bez násobku pozic."""
    import kraken102 as k
    import neutral94 as v
    m = k.market()
    row, index = m["row"], m["index"]
    old, _ = pickle.loads((l.LAB / "spolecne97-full.pkl").read_bytes())
    ok = {q: z[row] & m["alive"] & (m["med"] > 1e5) for q, z in lab.ok.items()}
    out = []
    for label, times in (("kraken", 1), ("kraken-horší", 2)):
        nets = []
        for s in (mix(lab, old, a), old):
            w = v.weights([q[row] for q in s.values()], list(ok.values()), lab.sigma[row], lab.beta[row])
            e = pd.DataFrame(k.account(w, m["price"], m["pay"], .0005, m["slip"] * times), index).iloc[31:-2]
            nets.append((e["gross"] + e.fund - e.cost)[first:last])
        new, base = nets
        g = lambda z: dict(rocne=(1 + z).prod() ** (365.25 / len(z)) - 1, sharpe=z.mean() / z.std() * 365 ** .5, dd=(1 - (1 + z).cumprod() / (1 + z).cumprod().cummax()).max())
        out.append(dict(market=label, **g(new), **{q + "97EU": z for q, z in g(base).items()}, **l.compare(new, base), **{f"cisty{y}": (1 + z).prod() - 1 for y, z in new.groupby(new.index.year)}))
    return pd.DataFrame(out)


def show(name, y):
    print("\n" + name + "\n" + y.round(4).to_string(index=False), flush=True)
    return y.assign(srovnani=name)


def main():
    pd.set_option("display.width", 250), pd.set_option("display.max_columns", 40)
    test = "--zkouska" in sys.argv
    assert test or "--open" in sys.argv and FROZEN.exists(), "nejdřív zmrazit pravidla"
    if test and "eu" not in sys.argv:
        lab = l.Lab("dev")
        x = signal(lab, "cbvse")
        show("94 se signálem proti 94, Binance, 2021 až 2024", lab.measure(lab.weights(lab.mix(x))))
        s, _ = pickle.loads((l.LAB / "spolecne97-dev.pkl").read_bytes())
        return show("97 se signálem proti 97, Binance, 2021 až 2024", lab.measure(lab.weights(mix(lab, s, x)), lab.weights(s)))
    lab = l.Lab("full")
    if test:
        return show("97EU se signálem proti 97EU, Kraken, do konce roku 2024", kraken(lab, signal(lab, "cbvse"), "2022-04-22", "2024-12-31"))
    x = signal(lab, fetch(lab.p.names))
    q = pd.Series((np.isfinite(x) & lab.ok[100]).sum(1), lab.p.index)["2025":]
    print("mincí s údajem denně", q.groupby(q.index.year).mean().round(0).to_dict(), "| data do", lab.p.index[-1])
    s, _ = pickle.loads((l.LAB / "spolecne97-full.pkl").read_bytes())
    w = lab.weights(lab.mix(x))
    np.savez_compressed(l.LAB / "weights109.npz", w=w.astype("f4"), names=np.array(lab.p.names))
    pd.concat([show("HLAVNÍ: 94 se signálem proti 94, Binance", lab.measure(w, first="2025-01-01")),
               show("97 se signálem proti 97, Binance", lab.measure(lab.weights(mix(lab, s, x)), lab.weights(s), first="2025-01-01")),
               show("97EU se signálem proti 97EU, Kraken", kraken(lab, x, "2025-01-01", None))]).to_csv(l.LAB / "open109.csv", index=False)


if __name__ == "__main__":
    main()
