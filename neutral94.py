"""Pokus 94: stejný signál jako 93, průměr čtyř velikostí koše a váhy neutrální k pohybu trhu. Pravidla v PLAN94.md."""
import json, sys
import numpy as np
import pandas as pd
import cross93 as x
import hourly91 as h
import holdout93 as z
import trend91 as t
from holdout92 import bootstrap

COUNTS = (40, 60, 80, 100)
VARIANTS = ("93", "kose", "beta", "94")


def betas(close, ok):
    """Citlivost měn na průměrný výnos koše za 60 dní, napůl stažená k jedné. Řádek d zná jen data do konce dne d."""
    r = pd.DataFrame(np.log(close)).diff()
    held = pd.DataFrame(ok).shift(1, fill_value=False)      # koš známý před začátkem dne
    m = r.where(held).mean(axis=1)
    b = r.rolling(60, min_periods=30).cov(m).div(m.rolling(60, min_periods=30).var(), axis=0)
    return (.5 + .5 * b).clip(0, 2.5).fillna(1.0).to_numpy()


def target(score, ok, sigma):
    """Cíl jednoho dne podle 93: longy a shorty po polovině, limit na měnu."""
    raw = np.where(ok, score / np.clip(sigma, .3, 3), 0)
    up, down = np.clip(raw, 0, None), np.clip(-raw, 0, None)
    if not (up.sum() > 0 and down.sum() > 0 and ok.sum() >= 10):
        return np.zeros_like(raw)
    return np.minimum(up / up.sum() / 2, .05) - np.minimum(down / down.sum() / 2, .05)


def neutral(goal, use, beta, cap=.05):
    """Nejmenší posun vah, po kterém je součet vah i součet vah × beta nulový."""
    if use.sum() < 10:
        return goal
    a = np.stack([np.ones(use.sum()), beta[use]])
    g = goal[use].copy()
    for _ in range(20):                                     # limit na měnu a neutralita se střídají, dokud neplatí obojí
        g = g - a.T @ np.linalg.lstsq(a @ a.T, a @ g, rcond=None)[0]
        g = g / max(1.0, np.abs(g).sum())
        if np.abs(g).max() <= cap + 1e-9:
            break
        g = np.clip(g, -cap, cap)
    out = np.zeros_like(goal)
    out[use] = g
    return out


def weights(scores, oks, sigma, beta=None, smooth=.2):
    """Průměr cílů jednotlivých košů, případná neutralizace a denní posun o pětinu k cíli."""
    n, m = sigma.shape
    out, w = np.zeros((n, m)), np.zeros(m)
    for i in range(n):
        goal = np.mean([target(s[i], ok[i], sigma[i]) for s, ok in zip(scores, oks)], 0)
        use = np.any([ok[i] for ok in oks], 0)
        if beta is not None and np.abs(goal).sum() > 0:
            goal = neutral(goal, use, beta[i])
        w = np.where(use, w + smooth * (goal - w), 0)
        out[i] = w
    return out


def build(label):
    """Skóre všech košů s mezipamětí."""
    p, plan, out = x.Panel(label).only_crypto(label), z.frozen(), {}
    for c in COUNTS:
        f = t.ROOT / f"neutral94-{label}-{c}.npz"
        if not f.exists():
            s, ok = z.scores(p, dict(plan, count=c))
            np.savez_compressed(f, s=s.astype("f4"), ok=ok)
            print("koš", c, flush=True)
        out[c] = np.load(f)
    return p, {c: a["s"].astype(float) for c, a in out.items()}, {c: a["ok"] for c, a in out.items()}


def variants(p, s, ok):
    b, sig, one, many = betas(p.close, ok[60]), p.sigma(), ([s[60]], [ok[60]]), ([s[c] for c in COUNTS], [ok[c] for c in COUNTS])
    return {"93": weights(*one, sig), "kose": weights(*many, sig), "beta": weights(*one, sig, b), "94": weights(*many, sig, b)}


def tilt(p, ok, net):
    """Citlivost čistého denního výnosu na průměrný výnos koše a výnos po jejím odečtení (ročně, s t-statistikou)."""
    price = p.price(0)
    r = np.zeros_like(price)
    r[:-1] = price[1:] / price[:-1] - 1
    m = pd.DataFrame(np.where(ok & np.isfinite(r), r, np.nan), p.index).mean(axis=1).reindex(net.index).fillna(0)
    a = np.stack([np.ones(len(m)), m], 1)
    k, *_ = np.linalg.lstsq(a, net, rcond=None)
    e = net - a @ k
    se = np.sqrt(np.diag(np.linalg.inv(a.T @ a)) * (e @ e) / (len(m) - 2))
    return dict(beta=k[1], alfa=k[0] * 365, t=k[0] / se[0])


def report(label, start, end):
    p, s, ok = build(label)
    w = variants(p, s, ok)
    rows = []
    for k in VARIANTS:
        for m in x.MARKETS:
            e = x.evaluate(p, w[k], m, start)[:end]
            rows.append(dict(var=k, market=m.label, **x.stats(e), **tilt(p, ok[60], e.net), b=bootstrap(e.net, 2000)[3]))
    y = pd.DataFrame(rows)
    y.to_csv(t.ROOT / f"neutral94-{label}.csv", index=False)
    h.show(y.drop(columns=["obrat", "hrube", "top3"]))
    e = x.evaluate(p, w["94"], x.MARKETS[0], start)[:end]
    for year, net in e.net.groupby(e.index.year):
        print("94", year, {k: round(float(v), 3) for k, v in tilt(p, ok[60], net).items()})
    return p, w


if __name__ == "__main__":
    if "--open" in sys.argv:
        p, w = report("full", "2025-01-01", "2026-12-31")
        np.savez_compressed(t.ROOT / "weights94.npz", w=w["94"].astype("f4"), names=np.array(p.names, object))
    else:
        report("dev", "2021-01-02", "2024-12-31")
