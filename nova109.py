"""Pokus 109: přidají verzi 94 něco data, která nejsou z Binance? Pravidla a znaménka jsou v PLAN109.md.

    python nova109.py R        jeden směr
    python nova109.py vse      průměr hlavních signálů všech směrů, které mají data
"""
import json, sys
import numpy as np
import pandas as pd
import cross93 as x
import lab95 as l
from burzy109 import OTHER

BOX = l.LAB / "m109"


def frame(lab, days, lag=0):
    """{mince: {den: hodnota}} na tabulku dnů rozhodnutí. Den D je celý známý v rozhodnutí o půlnoci po něm, `lag` přidá další dny."""
    a = pd.DataFrame({c: pd.Series(v, dtype=float) for c, v in days.items() if v})
    a.index = pd.to_datetime(a.index) + pd.Timedelta(days=1 + lag)
    return a.reindex(index=lab.p.index, columns=lab.p.names)


def exchange(lab, name):
    """Závěrečné ceny a obraty z jiné burzy. Přejmenovaná mince navazuje na své staré jméno."""
    raw = json.loads((BOX / f"{name}.json").read_text())
    pick = lambda c, i: {d: v[i] for k in (OTHER.get(c), c) if k and raw.get(k) for d, v in raw[k].items()}
    return tuple(frame(lab, {c: pick(c, i) for c in lab.p.names}) for i in (0, 1))


def surge(a, near=7, far=56):
    """Logaritmus průměru za `near` dní proti průměru předchozích `far` dní."""
    fresh = a.rolling(near, min_periods=near - 2).mean()
    return np.log(fresh / a.shift(near).rolling(far, min_periods=far // 2).mean())


def turnover(lab):
    """Denní obrat perpetualu na Binance v USDT."""
    return pd.DataFrame(lab.daily("flow-perp", "quote", "sum"), lab.p.index, lab.p.names).where(lambda q: q > 0)


def clean(lab, a):
    """Očistí signál o pořadí výnosu za 7 a 30 dní a růstu obratu na Binance. Počítá se jen mezi mincemi s údajem."""
    p = np.log(pd.DataFrame(lab.p.close, lab.p.index, lab.p.names))
    known = [p.diff(7), p.diff(30), surge(turnover(lab))]
    a, out = np.asarray(a, float), np.full(lab.ok[100].shape, np.nan)
    for t in range(len(a)):
        k = lab.ok[100][t] & np.isfinite(a[t]) & np.isfinite([q.to_numpy()[t] for q in known]).all(0)
        if k.sum() < 15:
            continue
        r = lambda v: (pd.Series(v[k]).rank().to_numpy() - .5) / k.sum() - .5
        z = np.column_stack([np.ones(k.sum())] + [r(q.to_numpy()[t]) for q in known])
        y = r(a[t])
        out[t, k] = y - z @ np.linalg.lstsq(z, y, rcond=None)[0]
    return out


def share(lab, name):
    _, quote = exchange(lab, name)
    return surge(quote / turnover(lab))


def premium(lab, name):
    price, _ = exchange(lab, name)
    gap = np.log(price / pd.DataFrame(lab.p.close, lab.p.index, lab.p.names))
    gap = gap.where(lab.ok[100])
    gap = gap.sub(gap.median(axis=1), axis=0)
    return gap.where(gap.abs() < .2).rolling(7, min_periods=5).mean()                    # větší rozdíl je jiná mince nebo jiná jednotka


SIGNALS = {
    "R": dict(podil=(lambda lab: share(lab, "coinbase"), "podíl Coinbase na obratu, růst 7 proti 56 dnům, znaménko plus"),
              premie=(lambda lab: premium(lab, "coinbase"), "cena na Coinbase proti Binance, průměr 7 dní, znaménko plus")),
    "K": dict(podil=(lambda lab: -share(lab, "upbit"), "podíl Upbitu na obratu, růst 7 proti 56 dnům, znaménko minus"),
              premie=(lambda lab: -premium(lab, "upbit"), "cena na Upbitu proti Binance, průměr 7 dní, znaménko minus")),
}


def picture(lab, a):
    """Kolik mincí má údaj a jak signál řadí výnos následujících 1, 3 a 7 dní. Jen informace, nerozhoduje."""
    days = (lab.p.index >= "2021-01-01") & (lab.p.index < "2024-12-24")
    price, rows = pd.DataFrame(lab.p.price(0), lab.p.index, lab.p.names), {}
    for hold in (1, 3, 7):
        y = (price.shift(-hold) / price - 1).where(lab.ok[100] & np.isfinite(a))
        c = pd.DataFrame(a, lab.p.index, lab.p.names).where(y.notna()).rank(axis=1).corrwith(y.rank(axis=1), axis=1)[days]
        rows[f"{hold} d"] = {**c.groupby(c.index.year).mean().round(4), "vše": round(c.mean(), 4), "t": round(c.mean() / c.std() * (c.count() / hold) ** .5, 1)}
    k = pd.Series((np.isfinite(a) & lab.ok[100]).sum(1), lab.p.index)[days]
    return pd.DataFrame(rows).T.to_string() + f"\nmincí s údajem denně {k.groupby(k.index.year).mean().round(0).to_dict()}"


def main(track):
    lab = l.Lab("dev")
    if track == "vse":
        new = {}
        for k, v in SIGNALS.items():
            try:
                new[k] = clean(lab, next(iter(v.values()))[0](lab))
            except FileNotFoundError:
                print("bez dat", k)
        lab.trial("109", "vse", lab.weights(lab.mix(new)), "průměr hlavních signálů směrů " + ", ".join(new))
        return
    for name, (make, note) in SIGNALS[track].items():
        a = clean(lab, make(lab))
        print(name, "\n", picture(lab, a), flush=True)
        lab.trial("109", f"{track}-{name}", lab.weights(lab.mix(a)), note)


if __name__ == "__main__":
    main(sys.argv[1])
