"""Naučí modely bota k začátku čtvrtletí přesně stejně jako výzkum. Výstup models94/ a models97/ patří do Gitu.

    python train94.py --quarter 2027-01-01 --update
"""
import argparse, hashlib, json, os, subprocess, sys
from pathlib import Path
import numpy as np
import pandas as pd
import cross93 as x
import model93 as m
import spolecne97
from bot94 import models

ROOT = Path(__file__).resolve().parent


def births(p, start):
    """Den, od kterého výzkum počítá stáří měny (po výpadku archivu delším než 3 dny začíná znovu)."""
    i = int(np.flatnonzero(p.index <= start)[-1])
    end = int(p.index[i].tz_localize("UTC").timestamp() * 1000)
    return {a: end - int(n) * 86_400_000 for a, n in zip(p.names, p.age[i]) if n > 0}


def similar(old, new, z, ok):
    """Pořadová shoda předpovědí předchozího a nového modelu na posledních 90 dnech. Nízká shoda znamená chybu v datech, ne nový poznatek."""
    q, use = z[-90:], ok[-90:]
    a, b = (x.rank(np.where(use, k.predict(q.reshape(-1, q.shape[-1])).reshape(use.shape), np.nan), use)[use] for k in (old, new))
    return float(np.corrcoef(a, b)[0, 1])


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--quarter", default="2026-10-01", help="začátek čtvrtletí, pro které model platí")
    a.add_argument("--update", action="store_true", help="nejdřív doplnit archiv do začátku čtvrtletí a znovu sestavit tabulky")
    a = a.parse_args()
    start = pd.Timestamp(a.quarter)
    if a.update:
        env = dict(os.environ, ARCHIVE_END=a.quarter)
        for step in (["data91.py", "--daily-month", (start - pd.Timedelta(days=1)).strftime("%Y-%m")], ["data92.py"], ["panel91.py"], ["panel92.py"]):
            subprocess.run([sys.executable, *step], cwd=ROOT, env=env, check=True)
    p = x.Panel("full").only_crypto("full")
    if p.index[-1] < start - pd.Timedelta(days=2):
        raise SystemExit("Archiv nekončí před začátkem čtvrtletí. Nejdřív doplňte data.")
    f, plan, out = x.features(p), json.loads((ROOT / "plan94.json").read_text(encoding="utf-8"))["hlavni"], ROOT / "models94"
    out.mkdir(exist_ok=True)
    meta = dict(quarter=a.quarter, features=list(f), context=6, files={}, born=births(p, start))
    past = sorted(f for f in out.glob("????-??-??.json") if f.stem < a.quarter)
    for count in plan["counts"]:                    # koš 60 měn používá i kontrolní verze 93
        ok = p.universe(count, plan["age"], plan["floor"])
        r, extra = m.ranks(p, f, ok), m.state(p, ok)
        for hold in plan["holds"]:
            tree, name = m.fit(p, r, ok, "lgb", start, hold, extra).booster_, f"{a.quarter}-{count}-{hold}.txt"
            if past:
                same = similar(models(past[-1], [count])[1][count][plan["holds"].index(hold)], tree, m.table(r, ok, extra), ok)
                print("shoda s modelem", past[-1].stem, count, hold, round(same, 3), flush=True)
                if same < .8:                      # sousední čtvrtletí se běžně shodují z 95 %
                    raise SystemExit("Nový model se příliš liší od předchozího, nejdřív zkontrolovat data.")
            raw = tree.model_to_string().encode()
            (out / name).write_bytes(raw)
            meta["files"][f"{count}-{hold}"] = dict(name=name, sha256=hashlib.sha256(raw).hexdigest())
    # Popis vzniká až po modelech, běžící bot tak nikdy nenajde neúplnou sadu.
    tmp = out / "popis.tmp"
    tmp.write_text(json.dumps(meta, indent=1), encoding="utf-8")
    os.replace(tmp, out / f"{a.quarter}.json")
    print("94", a.quarter, len(meta["files"]), "modelů", flush=True)
    names, born = p.names, meta["born"]
    del p, f, ok, r, extra                          # společné učení potřebuje paměť pro čtyři fáze
    spolecne97.train(a.quarter, names, born, ROOT / "models97")


if __name__ == "__main__":
    main()
