"""Společné měření pro pokus 106: účet na cenách Krakenu po hodinách, jen do konce roku 2024. Pravidla v PLAN106.md.

    m = Eu()                       # hodiny × mince: m.fill, m.close, m.usd, m.fund; dny × mince: m.med, m.open, m.slip
    e = m.run(w)                   # w: cílové váhy po hodinách, řádek NaN = držet kusy
    m.trial("W", "hlavni", w, "co se zkouší")
"""
import json, time
from research_lock import acquire
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent / "data"
LAB, FILE = ROOT / "lab95", ROOT / "kraken" / "dev106.npz"
STOP, FIRST = pd.Timestamp("2025-01-01"), "2022-04-22"


def build():
    """Vývojový výřez dat, aby se období od ledna 2025 nedalo otevřít omylem."""
    import kraken102 as k
    import trend91 as t
    m = json.loads((k.ROOT / "names.json").read_text())
    n = int((STOP - k.START) / pd.Timedelta(hours=1))
    bars = np.load(k.ROOT / "bars.npy", mmap_mode="r")[:n]
    use = [j for j, a in enumerate(m["names"]) if a in m["symbols"] and np.isfinite(bars[:, j, 3]).any()]
    names, x = [m["names"][j] for j in use], np.asarray(bars[:, use], float)
    cols = json.loads((t.ROOT / "PERP-names.json").read_text())
    rate = np.load(t.ROOT / "RATE-dev.npy", mmap_mode="r")
    a = int((k.START - t.START) / pd.Timedelta(hours=1))
    fund = np.nan_to_num(np.asarray(rate[a:a + n, [cols.index(q) for q in names]], float))
    usd = np.nan_to_num(x[..., 3] * x[..., 4])
    day = usd.reshape(n // 24, 24, -1).sum(1)
    med = np.vstack([np.zeros((1, len(use))), pd.DataFrame(day).rolling(30).median().fillna(0).to_numpy()[:-1]])
    alive = np.vstack([np.zeros((1, len(use)), bool), day[:-1] > 0])
    slip = np.exp(5.5953 - .30586 * np.log(np.clip(med, 1e3, None))) / 1e4
    np.savez_compressed(FILE, names=np.array(names), fill=x[..., :4].mean(-1), close=x[..., 3], high=x[..., 1], low=x[..., 2], usd=usd, fund=fund, med=med, open=alive & (med > 1e5), slip=slip)


class Eu:
    def __init__(self):
        if not FILE.exists():
            build()
        with np.load(FILE) as z:
            for k in z.files:
                setattr(self, k, z[k])
        self.names = [str(a) for a in self.names]
        self.time = pd.date_range("2022-03-22", periods=len(self.fill), freq="h")
        self.days = self.time[::24]
        # Hodina bez obchodu se nevyplní, zkusí se dalších pět, potom poslední známá cena.
        last = pd.DataFrame(self.close).ffill().shift(1).to_numpy()
        near = pd.DataFrame(self.fill).bfill(limit=5).to_numpy()
        self.price = np.where(np.isfinite(near), near, last)
        self.last = last                                    # poslední cena známá na začátku hodiny

    def run(self, w, first=FIRST, times=1.0, fee=.0005):
        """Účet po hodinách. Řádek h se rozhodl z dat do začátku hodiny h a plní se střední cenou hodiny h."""
        held, rows = np.zeros(w.shape[1]), np.zeros((len(w), 4))
        ret = np.vstack([self.price[1:] / self.price[:-1] - 1, np.zeros((1, w.shape[1]))])
        ret = np.where(np.isfinite(ret), ret, 0)
        pay = np.vstack([self.fund[1:], np.zeros((1, w.shape[1]))])     # platba na začátku další hodiny
        for h in range(len(w)):
            goal = held if np.isnan(w[h]).all() else np.nan_to_num(w[h])
            trade = np.abs(goal - held)
            gain, paid = (goal * ret[h]).sum(), -(goal * pay[h]).sum()
            rows[h] = gain, paid, (trade * (fee + self.slip[h // 24] * times)).sum(), trade.sum()
            held = goal * (1 + ret[h]) / (1 + gain)
        e = pd.DataFrame(rows, self.time[:len(w)], columns=["gross", "fund", "cost", "turnover"]).resample("D").sum()
        e["net"] = e["gross"] + e.fund - e.cost
        return e[first:]

    def daily(self, w, hour=0):
        """Denní váhy (řádek d = rozhodnutí na začátku dne d) na hodinovou síť."""
        out = np.full((len(self.time), w.shape[1]), np.nan)
        out[hour::24][:len(w)] = w
        return out

    def base(self):
        """Denní váhy účtu 97EU bez násobku, pro srovnání a korelaci."""
        file = LAB / "base106.npz"
        if not file.exists():
            import lab95 as l, neutral94 as v, pickle
            lab = l.Lab("dev")
            s, _ = pickle.loads((l.LAB / "spolecne97-dev.pkl").read_bytes())
            row = lab.p.index.get_indexer(self.days)
            col = [lab.p.names.index(a) if a in lab.p.names else -1 for a in self.names]
            use = np.zeros((len(row), len(lab.p.names)), bool)
            for j, c in enumerate(col):
                if c >= 0:
                    use[:, c] = self.open[:, j]
            k = row >= 0
            w = np.zeros((len(row), len(lab.p.names)))
            w[k] = v.weights([q[row[k]] for q in s.values()], [lab.ok[c][row[k]] & use[k] for c in s], lab.sigma[row[k]], lab.beta[row[k]])
            np.savez_compressed(file, w=np.where(np.array(col) >= 0, w[:, col], 0))
        return np.load(file)["w"]

    def report(self, e):
        c = (1 + e.net).cumprod()
        return dict(rocne=float(c.iloc[-1] ** (365.25 / len(e)) - 1), sharpe=float(e.net.mean() / e.net.std() * 365 ** .5), dd=float((1 - c / c.cummax()).max()), obrat=float(e.turnover.mean()),
                    **{f"r{y}": float((1 + g).prod() - 1) for y, g in e.net.groupby(e.index.year)})

    def trial(self, track, name, w, note="", fee=.0005, limit=3):
        """Změří variantu při běžném i dvojnásobném skluzu a zapíše ji do registru."""
        from lab95 import chance
        own = self.run(self.daily(self.base())).net
        rows = []
        for label, times in (("normal", 1.0), ("worse", 2.0)):
            e = self.run(w, times=times, fee=fee)
            rows.append(dict(market=label, **self.report(e), nahoda=chance(e.net), korelace=float(np.corrcoef(e.net, own.reindex(e.index))[0, 1])))
        return self.log(track, name, rows, note, limit)

    def log(self, track, name, rows, note="", limit=3):
        with acquire(LAB / "registry.lock"):
            f = LAB / "registry.jsonl"
            seen = {r["name"] for r in map(json.loads, f.read_text(encoding="utf-8").splitlines()) if r["track"] == track}
            if len(seen | {name}) > limit:
                raise SystemExit(f"Směr {track} vyčerpal {limit} variant.")
            with open(f, "a", encoding="utf-8") as out:
                out.write(json.dumps(dict(track=track, name=name, note=note, at=time.strftime("%Y-%m-%d %H:%M:%S"), rows=rows), ensure_ascii=False) + "\n")
        y = pd.DataFrame(rows)
        print(track, name, "|", note)
        print(y.round(3).to_string(index=False), flush=True)
        return y


if __name__ == "__main__":
    m = Eu()
    print(len(m.names), "mincí", m.time[0], m.time[-1], "| dostupných denně", m.open[31:].sum(1).mean().round(0))
    for times in (1, 2):
        print("97EU bez násobku, skluz ×", times, {k: round(v, 3) for k, v in m.report(m.run(m.daily(m.base()), times=times)).items()})
