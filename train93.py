"""Naučí modely bota 93 k začátku čtvrtletí přesně stejně jako výzkum. Výstup models93/ patří do Gitu."""
import argparse, hashlib, json, os, subprocess, sys
from pathlib import Path
import numpy as np
import pandas as pd
import cross93 as x
import holdout93 as z
import model93 as m

OUT = Path(__file__).resolve().parent / "models93"


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--quarter", default="2026-10-01", help="začátek čtvrtletí, pro které model platí")
    a.add_argument("--update", action="store_true", help="nejdřív doplnit archiv do začátku čtvrtletí a znovu sestavit tabulky")
    a = a.parse_args()
    start = pd.Timestamp(a.quarter)
    if a.update:
        env = dict(os.environ, ARCHIVE_END=a.quarter)
        for step in (["data91.py", "--daily-month", (start - pd.Timedelta(days=1)).strftime("%Y-%m")], ["data92.py"], ["panel91.py"], ["panel92.py"]):
            subprocess.run([sys.executable, *step], cwd=OUT.parent, env=env, check=True)
    p, plan = x.Panel("full").only_crypto("full"), z.frozen()
    if p.index[-1] < start - pd.Timedelta(days=2):
        raise SystemExit("Archiv nekončí před začátkem čtvrtletí. Nejdřív doplňte data.")
    ok = p.universe(plan["count"], plan["age"], plan["floor"])
    r = m.ranks(p, x.features(p), ok)
    OUT.mkdir(exist_ok=True)
    meta = dict(quarter=a.quarter, features=list(r), context=6, holds=plan["holds"], files={})
    for hold in plan["holds"]:
        booster = m.fit(p, r, ok, "lgb", start, hold, m.state(p, ok)).booster_
        text = booster.model_to_string()
        f = OUT / f"{a.quarter}-h{hold}.txt"
        f.write_bytes(text.encode())
        meta["files"][str(hold)] = dict(name=f.name, sha256=hashlib.sha256(text.encode()).hexdigest())
    (OUT / "current.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print(meta)


if __name__ == "__main__":
    main()
