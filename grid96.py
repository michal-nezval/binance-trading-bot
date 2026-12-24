"""Účet na jemnější časové síti pro pokus 96. Rozhodnutí každých `step` hodin, plnění průměrnou cenou následující hodiny.

    g = Grid(lab)                       # hodinová data od června 2020 ve sloupcích lab.p.names
    w = g.spread(lab.base)              # denní váhy rozepsané na síť (rozhodnutí v 0 UTC)
    g.trial("F", "nazev", w, "co se zkouší", step=6)

Řádek k sítě je rozhodnutí v čase g.at(step)[k]. Zná jen hodiny ukončené do tohoto okamžiku.
"""
import json, time
from research_lock import acquire
import numpy as np
import pandas as pd
import cross93 as x
import lab95 as l
import trend91 as t

SINCE = pd.Timestamp("2020-06-01")
LIMITS = {"F": 6, "G": 12, "H": 1, "L": 8, "N": 1, **dict.fromkeys("PSQRVKZT", 3)}


class Grid:
    def __init__(self, lab, wide=False):
        """`wide` přidá za sloupce lab.p.names i kontrakty, které se mezi nejobchodovanější nikdy nedostaly."""
        self.lab, self.names = lab, list(lab.p.names)
        names, cube = t.load("PERP", lab.label)
        if wide:
            seen = [n for j, n in enumerate(names) if n not in self.names and np.isfinite(cube[12::24, j, t.C]).any()]
            self.names += seen
        file = l.LAB / f"bars-{lab.label}{'-wide' if wide else ''}.npy"
        if not file.exists():
            rate = np.load(t.ROOT / f"RATE-{lab.label}.npy", mmap_mode="r")
            a, use = int((SINCE - t.START) / pd.Timedelta(hours=1)), [names.index(n) for n in self.names]
            out = np.full((len(cube) - a, len(use), 7), np.nan, np.float32)
            for i in range(0, len(use), 40):                    # po částech kvůli paměti
                out[:, i:i + 40, :6] = cube[a:, use[i:i + 40]]
                out[:, i:i + 40, 6] = rate[a:, use[i:i + 40]]
            tmp = file.with_suffix(f".{time.time_ns()}.npy")
            np.save(tmp, out)
            tmp.replace(file)
        self.bars = np.load(file, mmap_mode="r")                # open, high, low, close, base, quote, sazba
        self.hours = len(self.bars)
        close = pd.DataFrame(np.asarray(self.bars[..., t.C], float)).ffill(limit=48).to_numpy()
        with np.errstate(all="ignore"):
            v = np.asarray(self.bars[..., t.Q], float) / np.asarray(self.bars[..., t.BASE], float)
        before = np.vstack([close[:1], close[:-1]])
        self.fill = np.where(np.isfinite(v) & (v > 0), v, before)   # cena plnění v hodině h
        self.last = before                                      # poslední cena známá na začátku hodiny h
        self.paid = np.nancumsum(np.vstack([np.zeros((1, close.shape[1])), np.asarray(self.bars[..., 6], float)]), 0)

    def at(self, step=6):
        return pd.date_range(SINCE, periods=self.hours // step, freq=f"{step}h")

    def spread(self, w, step=6):
        """Denní váhy (řádek = rozhodnutí v lab.p.index) na síť: během dne se drží jednotky, ne váhy."""
        at = self.at(step)
        day = self.lab.p.index.get_indexer(at)
        out = np.full((len(at), self.fill.shape[1]), np.nan)
        out[day >= 0] = 0.0
        out[day >= 0, :w.shape[1]] = w[day[day >= 0]]
        return out                                              # NaN = beze změny jednotek

    def evaluate(self, w, market=x.NORMAL, step=6, first="2021-01-02", heavy=None):
        """Čistý výnos po krocích. Řádek NaN znamená, že se v tom kroku neobchoduje a drží se jednotky. `heavy` označí obchody s dvojnásobným skluzem."""
        h = np.arange(len(w)) * step + market.delay
        h = h[h + step < self.hours]
        ret = self.fill[h + step] / self.fill[h] - 1
        ret = np.where(np.isfinite(ret), ret, 0)
        pay = self.paid[h + step + 1] - self.paid[h + 1]        # platby po hodině plnění až do hodiny dalšího plnění včetně
        n = len(h)
        gross, fund, cost, turn = (np.zeros(n) for _ in range(4))
        held = np.zeros(w.shape[1])
        for k in range(n):
            goal = held if np.isnan(w[k]).all() else np.nan_to_num(w[k])
            trade = np.abs(goal - held)
            turn[k], cost[k] = trade.sum(), trade.sum() * (market.fee + market.slip) + (0 if heavy is None else trade[heavy[k]].sum() * market.slip)
            gross[k], fund[k] = (goal * ret[k]).sum(), -(goal * pay[k]).sum()
            held = goal * (1 + ret[k]) / (1 + gross[k])
        e = pd.DataFrame(dict(gross=gross, fund=fund, cost=cost, turnover=turn), self.at(step)[:n])
        e["net"] = e["gross"] + e.fund - e.cost
        day = e.index.floor("D")
        whole = day.value_counts().reindex(day.unique()) == 24 // step      # neúplný poslední den se nepočítá
        return e.groupby(day).sum()[whole.to_numpy()][first:]

    def measure(self, w, step=6, first="2021-01-02", markets=x.MARKETS, heavy=None):
        rows, base = [], self.spread(self.lab.base, step)
        for k in markets:
            e, b = self.evaluate(w, k, step, first, heavy), self.evaluate(base, k, step, first)
            q = lambda z: dict(rocne=(1 + z.net).prod() ** (365.25 / len(z)) - 1, sharpe=z.net.mean() / z.net.std() * 365 ** .5,
                               dd=(1 - (1 + z.net).cumprod() / (1 + z.net).cumprod().cummax()).max(), obrat=z.turnover.mean())
            m = self.market().reindex(e.index).fillna(0)
            a = np.stack([np.ones(len(m)), m], 1)
            beta = float(np.linalg.lstsq(a, e.net, rcond=None)[0][1])
            s, z = q(e), q(b)
            rows.append(dict(market=k.label, **s, sharpe94=z["sharpe"], dd94=z["dd"], beta=beta, **l.compare(e.net, b.net), korelace=float(np.corrcoef(e.net, b.net)[0, 1])))
        return pd.DataFrame(rows)

    def market(self):
        """Denní výnos průměru koše 60 měn mezi plněními."""
        p = self.lab.p
        r = p.price(0)[1:] / p.price(0)[:-1] - 1
        ok = self.lab.ok[60][:-1] & np.isfinite(r)
        return pd.Series(np.where(ok, r, 0).sum(1) / np.maximum(ok.sum(1), 1), p.index[:-1])

    def trial(self, track, name, w, note="", step=6, heavy=None):
        """Změří a zapíše variantu do stejného registru jako lab95."""
        with acquire(l.LAB / "registry.lock"):
            log = l.LAB / "registry.jsonl"
            seen = {r["name"] for r in map(json.loads, log.read_text(encoding="utf-8").splitlines()) if r["track"] == track}
            if len(seen | {name}) > LIMITS[track]:
                raise SystemExit(f"Směr {track} vyčerpal {LIMITS[track]} variant.")
            y = self.measure(w, step, heavy=heavy)
            with open(log, "a", encoding="utf-8") as f:
                f.write(json.dumps(dict(track=track, name=name, note=note, step=step, at=time.strftime("%Y-%m-%d %H:%M:%S"), rows=y.round(5).to_dict("records")), ensure_ascii=False) + "\n")
        np.savez_compressed(l.LAB / f"trial-{track}-{name}.npz", w=w.astype("f4"), step=step)
        with pd.option_context("display.width", 250, "display.max_columns", 40):
            print(track, name, "|", note)
            print(y.round(3).to_string(index=False), flush=True)
        return y


if __name__ == "__main__":
    lab = l.Lab()
    g = Grid(lab)
    for step in (24, 6, 4):                                     # denní verze musí na každé síti vyjít stejně jako v cross93
        for m in x.MARKETS:
            e, d = g.evaluate(g.spread(lab.base, step), m, step), x.evaluate(lab.p, lab.base, m, "2021-01-02")
            q = pd.concat([e.net, d.net], axis=1).dropna()
            print(step, m.label, "roční výnos", round(e.net.mean() * 365, 4), round(d.net.mean() * 365, 4), "největší denní rozdíl", round((q.iloc[:, 0] - q.iloc[:, 1]).abs().max(), 6), "korelace", round(q.corr().iloc[0, 1], 6))
