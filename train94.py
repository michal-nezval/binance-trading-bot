"""Naučí modely bota k začátku čtvrtletí přesně stejně jako výzkum. Výstup models94/ patří do Gitu.

    python train94.py --quarter 2027-01-01 --update
"""
import argparse, hashlib, json, os, subprocess, sys
from pathlib import Path
import numpy as np
import pandas as pd
import cross93 as x
import model93 as m

ROOT = Path(__file__).resolve().parent


def births(p, start):
    """Den, od kterého výzkum počítá stáří měny (po výpadku archivu delším než 3 dny začíná znovu)."""
    i = int(np.flatnonzero(p.index <= start)[-1])
    end = int(p.index[i].tz_localize("UTC").timestamp() * 1000)
    return {a: end - int(n) * 86_400_000 for a, n in zip(p.names, p.age[i]) if n > 0}


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--quarter", default="2026-10-01", help="začátek čtvrtletí, pro které model platí")
    a.add_argument("--update", action="store_true", help="nejdřív doplnit archiv do začátku čtvrtletí a znovu sestavit tabulky")
    a.add_argument("--versions", default="94,93")
    a = a.parse_args()
    start = pd.Timestamp(a.quarter)
    if a.update:
        env = dict(os.environ, ARCHIVE_END=a.quarter)
        for step in (["data91.py", "--daily-month", (start - pd.Timedelta(days=1)).strftime("%Y-%m")], ["data92.py"], ["panel91.py"], ["panel92.py"]):
            subprocess.run([sys.executable, *step], cwd=ROOT, env=env, check=True)
    p = x.Panel("full").only_crypto("full")
    if p.index[-1] < start - pd.Timedelta(days=2):
        raise SystemExit("Archiv nekončí před začátkem čtvrtletí. Nejdřív doplňte data.")
    f, done = x.features(p), {}
    for version in a.versions.split(","):
        plan = json.loads((ROOT / f"plan{version}.json").read_text(encoding="utf-8"))["hlavni"]
        out = ROOT / f"models{version}"
        out.mkdir(exist_ok=True)
        meta = dict(quarter=a.quarter, features=list(f), context=6, files={}, born=births(p, start))
        for count in plan.get("counts") or [plan["count"]]:
            if count not in done:
                ok = p.universe(count, plan["age"], plan["floor"])
                r, extra = m.ranks(p, f, ok), m.state(p, ok)
                done[count] = {hold: m.fit(p, r, ok, "lgb", start, hold, extra).booster_.model_to_string().encode() for hold in plan["holds"]}
            for hold, raw in done[count].items():
                name = f"{a.quarter}-{count}-{hold}.txt"
                (out / name).write_bytes(raw)
                meta["files"][f"{count}-{hold}"] = dict(name=name, sha256=hashlib.sha256(raw).hexdigest())
        # Popis vzniká až po modelech, běžící bot tak nikdy nenajde neúplnou sadu.
        tmp = out / "popis.tmp"
        tmp.write_text(json.dumps(meta, indent=1), encoding="utf-8")
        os.replace(tmp, out / f"{a.quarter}.json")
        print(version, a.quarter, len(meta["files"]), "modelů")


if __name__ == "__main__":
    main()
