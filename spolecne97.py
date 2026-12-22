"""Pokus 97: jedny stromy pro všechny koše a čtyři fáze dne. Jinak přesně verze 94. Pravidla v PLAN97.md.

    python spolecne97.py            kontrola na letech 2021 až 2024
    python spolecne97.py --open     jediný výpočet let 2025 a 2026 po zmrazení

Modely pro živý účet ukládá do models97/ funkce `train`, volá ji train94.py.
"""
import argparse, hashlib, json, os, pickle
import numpy as np
import pandas as pd
import cross93 as x
import lab95 as l
import model93 as m
import neutral94 as v
import trend91 as t

PHASES, HOLDS, TIMES = (0, 6, 12, 18), (1, 3, 7), 12


class Phase(x.Panel):
    """Denní tabulky dnů končících v `hour` UTC. Stejné vzorce jako cross93.Panel, jen posunutý začátek."""

    def __init__(self, label, hour, names):
        cols, cube = t.load("PERP", label)
        use = [cols.index(a) for a in names]
        self.names, self.exec, self.n = list(names), {}, (len(cube) - hour) // 24
        part = np.empty((self.n * 24, len(use), 6), np.float32)
        for i in range(0, len(use), 50):
            part[:, i:i + 50] = cube[hour:hour + self.n * 24][:, use[i:i + 50]]
        self.cube, self.d = part, t.daily(part)
        self.index = t.START + pd.to_timedelta(np.arange(self.n) + 1, "D") + pd.Timedelta(hours=hour)
        self.liquid, self.age = t.rolling_median(self.d["quote"], 30), t.ages(self.d["close"], 3)
        rate = np.load(t.ROOT / f"RATE-{label}.npy", mmap_mode="r")
        paid = np.nan_to_num(np.asarray(rate[hour:hour + self.n * 24][:, use]).astype(float)).reshape(self.n, 24, -1)
        self.fund, self.next = paid.sum(1), np.zeros((self.n, len(use)))
        self.next[:-2] = paid[1:-1, 1:].sum(1) + paid[2:, 0]
        self.close = pd.DataFrame(self.d["close"].astype(float)).ffill(limit=2).to_numpy()
        self.crypto = np.zeros((self.n, len(use)), bool)
        for quote in ("USDT", "USDC"):
            spot, bars = t.load(quote, label)
            for j, a in enumerate(names):
                if a in spot:
                    c = ~np.isnan(np.asarray(bars[hour:hour + self.n * 24, spot.index(a), t.C]))
                    c = np.concatenate([c, np.zeros(self.n * 24 - len(c), bool)])
                    self.crypto[:, j] |= c.reshape(self.n, 24).any(1)
        self.sigma(), self.price(0)
        self.cube = None


def table(p, counts):
    """Příklady jedné fáze: vstupy, cíle a členství pro každý koš."""
    f, out = x.features(p), {}
    for c in counts:
        ok = p.universe(c, 30, 5e6)
        r = m.ranks(p, f, ok)
        out[c] = dict(ok=ok, z=m.table(r, ok, m.state(p, ok)), y={h: m.goal(p, ok, h).astype(np.float32) for h in HOLDS}, fixed=x.rank(np.where(ok, m.fixed(r), np.nan), ok))
    return out


def fit(rows, start, hold):
    """Jeden model ze všech košů a fází. Jen příklady, jejichž výsledek byl k `start` celý známý."""
    import lightgbm as lgb
    tx, ty = [], []
    for index, tables in rows:
        past = np.flatnonzero(index <= start - pd.Timedelta(days=hold + 1))
        for a in tables.values():
            k = a["ok"][past]
            tx.append(a["z"][past][k])
            ty.append(a["y"][hold][past][k])
    return lgb.LGBMRegressor(n_estimators=150, learning_rate=.03, num_leaves=15, min_child_samples=500 * TIMES, subsample=.7, subsample_freq=1,
                             colsample_bytree=.6, reg_lambda=10 * TIMES, n_jobs=2, random_state=93, verbose=-1).fit(np.concatenate(tx), np.concatenate(ty)).booster_


def scores(label, names, counts=v.COUNTS, first="2021-01-01"):
    """Skóre v 0 UTC pro každý koš."""
    file = l.LAB / f"spolecne97-{label}.pkl"
    if file.exists():
        return pickle.loads(file.read_bytes())
    rows, home = [], None
    for hour in PHASES:
        p = Phase(label, hour, names)
        a = table(p, counts)
        rows.append((p.index, a))
        home = home or (p.index, a)
        print("fáze", hour, p.n, flush=True)
    index, a = home
    cuts = list(pd.date_range(first, index[-1], freq="3MS")) + [index[-1] + pd.Timedelta(days=1)]
    parts = {c: [] for c in counts}
    with l.slot():
        for hold in HOLDS:
            out = {c: np.full(a[c]["ok"].shape, np.nan) for c in counts}
            for start, stop in zip(cuts[:-1], cuts[1:]):
                g, now = fit(rows, start, hold), np.flatnonzero((index >= start) & (index < stop))
                for c in counts:
                    z = a[c]["z"][now]
                    out[c][now] = np.where(a[c]["ok"][now], g.predict(z.reshape(-1, z.shape[-1]), num_threads=2).reshape(z.shape[:2]), np.nan)
            for c in counts:
                parts[c].append(x.rank(out[c], a[c]["ok"]))
            print("výhled", hold, "hotovo", flush=True)
    s = {}
    for c in counts:
        ok = a[c]["ok"]
        n = lambda q: x.rank(np.where(ok, q, np.nan), ok)
        s[c] = n(a[c]["fixed"] + n(np.mean(parts[c], 0)))
    file.write_bytes(pickle.dumps((s, {c: a[c]["ok"] for c in counts})))
    return s, {c: a[c]["ok"] for c in counts}


def train(quarter, names, born, out):
    """Tři modely (výhled 1, 3 a 7 dní) k začátku čtvrtletí, stejné jako ve výzkumu."""
    start, rows = pd.Timestamp(quarter), []
    for hour in PHASES:
        p = Phase("full", hour, names)
        rows.append((p.index, table(p, v.COUNTS)))
    out.mkdir(exist_ok=True)
    meta = dict(quarter=quarter, features=list(x.features(p)), context=6, files={}, born=born)
    for hold in HOLDS:
        raw, name = fit(rows, start, hold).model_to_string().encode(), f"{quarter}-vse-{hold}.txt"
        (out / name).write_bytes(raw)
        meta["files"][f"vse-{hold}"] = dict(name=name, sha256=hashlib.sha256(raw).hexdigest())
    tmp = out / "popis.tmp"
    tmp.write_text(json.dumps(meta, indent=1), encoding="utf-8")
    os.replace(tmp, out / f"{quarter}.json")
    print("97", quarter, len(meta["files"]), "modelů")


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--open", action="store_true")
    a = a.parse_args()
    if a.open and not (t.ROOT.parents[1] / "plan97-nova.json").exists():
        raise SystemExit("Nejdřív zmrazit pravidla do plan97-nova.json.")
    lab = l.Lab("full" if a.open else "dev")
    s, ok = scores(lab.label, lab.p.names)
    for c in v.COUNTS:
        assert (ok[c] == lab.ok[c]).all(), "koše fáze 0 se musí shodovat s verzí 94"
    w = lab.weights(s)
    if a.open:
        np.savez_compressed(l.LAB / "weights97.npz", w=w.astype("f4"), names=np.array(lab.p.names))
        y = lab.measure(w, first="2025-01-01")
    else:
        import grid96
        g = grid96.Grid(lab)
        y = g.trial("H", "spolecne-kose-faze", g.spread(w, 24), "jeden model ze čtyř košů a čtyř fází, obchod v 0 UTC", 24)
    y.to_csv(l.LAB / f"spolecne97-{lab.label}.csv", index=False)
    print(y.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
