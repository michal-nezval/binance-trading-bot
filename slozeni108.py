"""Pokus 108: složení pěti modelů se stromy verze 97 a vyhodnocení. Zapsáno dřív, než byl hotový poslední model a než se spočítal první účet.

    python slozeni108.py

Pořadí a definice jsou pevné: nejdřív každý model samostatně místo stromů, potom „společně“ a „soutěž“ podle PLAN108.md.
"""
import numpy as np
import pandas as pd
import cross93 as x
import eu106
import lab95 as l
import modely108 as t
import neutral94 as v

MODELS = ("neuron", "pamet", "pozornost", "lesy", "hodiny")
MEMORY, START = 180, 60         # dní historie přesnosti v soutěži a od kolika se začne vážit


def together(lab, ranks):
    """Prostý průměr pořadí všech modelů."""
    return {c: x.rank(np.where(lab.ok[c], np.mean([r[c] for r in ranks], 0), np.nan), lab.ok[c]) for c in v.COUNTS}


def contest(lab, ranks):
    """Váha modelu = jeho průměrná jednodenní přesnost za posledních 180 dní, záporná se bere jako nula.

    Rozhodnutí dne d se vyplní až v hodině po půlnoci a jeho výsledek je celý známý o den později. V den d jsou tedy známé jen dny do d - 2."""
    past = np.stack([t.accuracy(lab, r).where(lab.p.index >= "2021-01-01").shift(2).rolling(MEMORY, min_periods=START).mean().to_numpy() for r in ranks], 1)
    w = np.clip(np.nan_to_num(past, nan=0.0), 0, None)
    w = np.where(w.sum(1, keepdims=True) > 0, w, 1.0)
    w /= w.sum(1, keepdims=True)
    out = {c: x.rank(np.where(lab.ok[c], sum(w[:, [k]] * r[c] for k, r in enumerate(ranks)), np.nan), lab.ok[c]) for c in v.COUNTS}
    return out, pd.DataFrame(w, lab.p.index)


def main():
    lab, eu = l.Lab("dev"), eu106.Eu()
    names = MODELS + ("stromy97",)
    ranks = [t.ranked(lab, n) for n in names]
    y = np.stack([r[100][(lab.p.index >= "2021-01-01") & (lab.p.index < "2025-01-01")][lab.ok[100][(lab.p.index >= "2021-01-01") & (lab.p.index < "2025-01-01")]] for r in ranks])
    print("shoda modelů\n", pd.DataFrame(np.corrcoef(y), names, names).round(2).to_string(), flush=True)
    for n, r in zip(MODELS, ranks):
        t.trial(lab, eu, n, r, "jediný model místo stromů verze 97")
    t.trial(lab, eu, "spolecne", together(lab, ranks), "hlavní varianta: průměr pěti modelů a stromů verze 97")
    s, w = contest(lab, ranks)
    print("váhy v soutěži po letech\n", w["2021":"2024"].groupby(w["2021":"2024"].index.year).mean().set_axis(names, axis=1).round(2).to_string())
    t.trial(lab, eu, "soutez", s, "váhy podle přesnosti za předchozích 180 dní")


if __name__ == "__main__":
    main()
