"""Společný základ pokusu 108: učebnice příkladů, dopředné učení a měření. Pravidla v PLAN108.md. Data končí rokem 2024.

    python modely108.py              postaví učebnici a referenční stromy verze 97

    r = rows()                       příklady všech fází a košů, viz popis u build()
    for start, stop in cuts(): ...   učit na past(r, start, hold), předpovídat today(r, start, stop)
    keep("neuron", {40: a, ...})     předpověď: dny × mince pro každý koš (nebo jen {100: a}), vyšší = lepší
"""
import json, pickle, time
from research_lock import acquire
import numpy as np
import pandas as pd
import cross93 as x
import lab95 as l
import neutral94 as v
import spolecne97 as sp

BOX = l.LAB / "m108"
HOLDS = sp.HOLDS


def build():
    """Řádek = mince v koši v okamžiku rozhodnutí. z: 15 pořadí v koši a 6 údajů o trhu, y: cíle pro 1, 3 a 7 dní, time: hodiny od 1970."""
    BOX.mkdir(exist_ok=True)
    lab = l.Lab("dev")
    parts = {k: [] for k in ("phase", "basket", "day", "coin", "time", "z", "y")}
    for hour in sp.PHASES:
        p = sp.Phase("dev", hour, lab.p.names)
        tables = sp.table(p, v.COUNTS)
        stamp = (p.index - pd.Timestamp(0)) // pd.Timedelta(hours=1)
        for c, a in tables.items():
            d, j = np.nonzero(a["ok"])
            parts["phase"].append(np.full(len(d), hour, np.uint8))
            parts["basket"].append(np.full(len(d), c, np.uint8))
            parts["day"].append(d.astype(np.int32))
            parts["coin"].append(j.astype(np.int32))
            parts["time"].append(stamp.to_numpy()[d].astype(np.int32))
            parts["z"].append(a["z"][d, j].astype(np.float32))
            parts["y"].append(np.stack([a["y"][h][d, j] for h in HOLDS], 1).astype(np.float32))
        # Surová denní tabulka fáze pro sítě, které čtou průběh: řádek d končí v index[d], cena plnění je až po rozhodnutí.
        np.savez_compressed(BOX / f"panel-{hour}.npz", time=stamp.to_numpy(), **{k: np.asarray(q, np.float32) for k, q in p.d.items() if np.asarray(q).ndim == 2},
                            fund=p.fund.astype(np.float32), sigma=p.sigma().astype(np.float32), ok=tables[100]["ok"])
        if hour == 0:
            np.savez_compressed(BOX / "fixed.npz", **{str(c): a["fixed"] for c, a in tables.items()})
        print("fáze", hour, flush=True)
    for k, a in parts.items():
        np.save(BOX / f"rows-{k}.npy", np.concatenate(a))


def rows():
    return {k: np.load(BOX / f"rows-{k}.npy", mmap_mode="r") for k in ("phase", "basket", "day", "coin", "time", "z", "y")}


def panel(hour=0):
    with np.load(BOX / f"panel-{hour}.npz") as z:
        return {k: z[k] for k in z.files}


def cuts(first="2021-01-01", months=6, end="2025-01-01"):
    a = list(pd.date_range(first, end, freq=f"{months}MS"))
    return list(zip(a[:-1], a[1:]))


def hours(t):
    return int((pd.Timestamp(t) - pd.Timestamp(0)) / pd.Timedelta(hours=1))


def past(r, start, hold, baskets=None):
    """Příklady, jejichž výsledek byl k `start` celý známý."""
    k = r["time"] <= hours(start) - 24 * (hold + 1)
    return np.flatnonzero(k if baskets is None else k & np.isin(r["basket"], baskets))


def today(r, start, stop, baskets=None):
    """Řádky k předpovědi: rozhodnutí v 0 UTC v daném období."""
    k = (r["phase"] == 0) & (r["time"] >= hours(start)) & (r["time"] < hours(stop))
    return np.flatnonzero(k if baskets is None else k & np.isin(r["basket"], baskets))


def blank(lab):
    return {c: np.full(lab.ok[c].shape, np.nan) for c in v.COUNTS}


def put(out, r, at, values):
    for c in v.COUNTS:
        k = r["basket"][at] == c
        out[c][r["day"][at[k]], r["coin"][at[k]]] = values[k]


def keep(name, preds):
    np.savez_compressed(BOX / f"pred-{name}.npz", **{str(c): a.astype(np.float32) for c, a in preds.items()})


def ranked(lab, name):
    """Pořadí předpovědi v každém koši. Model s jedinou předpovědí pro koš 100 se v menších koších přeřadí."""
    with np.load(BOX / f"pred-{name}.npz") as z:
        return {c: x.rank(np.where(lab.ok[c], z[str(c)] if str(c) in z.files else z["100"], np.nan), lab.ok[c]) for c in v.COUNTS}


def score(lab, learned):
    """Pevná polovina a naučená polovina, stejně jako verze 97."""
    out = {}
    with np.load(BOX / "fixed.npz") as fixed:
        for c in v.COUNTS:
            n = lambda q: x.rank(np.where(lab.ok[c], q, np.nan), lab.ok[c])
            out[c] = n(fixed[str(c)] + n(learned[c]))
    return out


def reference(lab):
    """Naučená polovina verze 97, stejný postup jako spolecne97.scores."""
    import lightgbm as lgb
    r, out = rows(), []
    with l.slot():
        for i, hold in enumerate(HOLDS):
            part = blank(lab)
            for start, stop in cuts(months=3):
                k = np.concatenate([np.flatnonzero((r["phase"] == h) & (r["basket"] == c) & (r["time"] <= hours(start) - 24 * (hold + 1))) for h in sp.PHASES for c in v.COUNTS])
                g = lgb.LGBMRegressor(n_estimators=150, learning_rate=.03, num_leaves=15, min_child_samples=500 * sp.TIMES, subsample=.7, subsample_freq=1, colsample_bytree=.6,
                                      reg_lambda=10 * sp.TIMES, n_jobs=2, random_state=93, verbose=-1).fit(r["z"][k], r["y"][k, i]).booster_
                at = today(r, start, stop)
                put(part, r, at, g.predict(r["z"][at], num_threads=2))
            out.append({c: x.rank(part[c], lab.ok[c]) for c in v.COUNTS})
            print("výhled", hold, flush=True)
    keep("stromy97", {c: np.where(lab.ok[c], np.mean([o[c] for o in out], 0), np.nan) for c in v.COUNTS})


def kraken_weights(eu, lab, s):
    """Váhy na dnech a mincích eu106, stejně jako Eu.base."""
    row = lab.p.index.get_indexer(eu.days)
    col = np.array([lab.p.names.index(a) if a in lab.p.names else -1 for a in eu.names])
    use = np.zeros((len(row), len(lab.p.names)), bool)
    use[:, col[col >= 0]] = eu.open[:, col >= 0]
    k = row >= 0
    w = np.zeros((len(row), len(lab.p.names)))
    w[k] = v.weights([q[row[k]] for q in s.values()], [lab.ok[c][row[k]] & use[k] for c in s], lab.sigma[row[k]], lab.beta[row[k]])
    return np.where(col >= 0, w[:, col], 0)


def accuracy(lab, learned, hold=1):
    """Denní pořadová korelace předpovědi s relativním výnosem následujícího dne v koši 100."""
    import model93 as m
    y, ok = m.goal(lab.p, lab.ok[100], hold), lab.ok[100]
    a = np.where(ok, learned[100], np.nan)
    a, b = a - np.nanmean(a, 1, keepdims=True), np.where(ok, y, np.nan)
    b = b - np.nanmean(b, 1, keepdims=True)
    with np.errstate(all="ignore"):
        return pd.Series(np.nansum(a * b, 1) / np.sqrt(np.nansum(a * a, 1) * np.nansum(b * b, 1)), lab.p.index)


def trial(lab, eu, name, learned, note=""):
    """Změří variantu proti verzi 97 na Binance i na Krakenu a zapíše ji do registru."""
    old = score(lab, ranked(lab, "stromy97"))
    s, rows_ = score(lab, learned), []
    a, b = lab.weights(s), lab.weights(old)
    y = lab.measure(a, b).to_dict("records")
    ka, kb = kraken_weights(eu, lab, s), kraken_weights(eu, lab, old)
    for label, times in (("kraken", 1.0), ("kraken-worse", 2.0)):
        e, f = eu.run(eu.daily(ka), times=times), eu.run(eu.daily(kb), times=times)
        q = eu.report(e)
        rows_.append(dict(market=label, **{k: q[k] for k in ("rocne", "sharpe", "dd", "obrat")}, **{"cisty" + k[1:]: z for k, z in q.items() if k.startswith("r2")}, sharpe97=eu.report(f)["sharpe"], **l.compare(e.net, f.net), korelace=float(np.corrcoef(e.net, f.net)[0, 1])))
    ic = accuracy(lab, learned)["2021":"2024-12-29"]
    out = y + rows_
    with acquire(l.LAB / "registry.lock"):
        with open(l.LAB / "registry.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(dict(track="108", name=name, note=note, at=time.strftime("%Y-%m-%d %H:%M:%S"), ic=float(ic.mean()), rows=json.loads(pd.DataFrame(out).round(5).to_json(orient="records"))), ensure_ascii=False) + "\n")
    with pd.option_context("display.width", 260, "display.max_columns", 40):
        print("108", name, "|", note, "| přesnost", round(ic.mean(), 4), ic.groupby(ic.index.year).mean().round(4).to_dict())
        print(pd.DataFrame(y)[["market", "rocne", "sharpe", "sharpe94", "dd", "obrat", "beta", "rozdil", "nahoda", "r2021", "r2022", "r2023", "r2024", "korelace"]].rename(columns={"sharpe94": "sharpe97"}).round(3).to_string(index=False))
        print(pd.DataFrame(rows_).round(3).to_string(index=False), flush=True)
    return out


if __name__ == "__main__":
    lab = l.Lab("dev")
    if not (BOX / "rows-y.npy").exists():
        build()
    if not (BOX / "pred-stromy97.npz").exists():
        reference(lab)
    s, _ = pickle.loads((l.LAB / "spolecne97-dev.pkl").read_bytes())
    mine = score(lab, ranked(lab, "stromy97"))
    i = (lab.p.index >= "2021-01-01") & (lab.p.index < "2025-01-01")
    print("shoda s verzí 97:", {c: float(np.abs(mine[c][i] - s[c][i]).max()) for c in s})
