"""Tabulky perpetualů: hodinové svíčky a sazby financování zarovnané na měny ze spotového archivu."""
import io, json, zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
import pandas as pd
from panel91 import END, HOLDOUT, HOUR, LABELS, ROOT, T0, forget, one, tradable

# Kontrakty na tisíc nebo milion mincí a jejich spotové názvy
SCALE = ("1000000", "1000", "1M")


def spot_name(base, spots):
    if base in spots:
        return base, 1.0
    for s in SCALE:
        if base.startswith(s) and base[len(s):] in spots:
            return base[len(s):], 1e6 if s in ("1000000", "1M") else 1e3
    return base, 1.0


def funding(job):
    pair, paths = job
    n = (END - T0) // HOUR
    out = np.zeros(n, np.float32)
    seen = np.zeros(n, bool)
    for p in paths:
        with zipfile.ZipFile(p) as z:
            raw = z.read(z.namelist()[0])
        head = raw[:9].lower().startswith(b"calc_time")
        x = pd.read_csv(io.BytesIO(raw), header=None, skiprows=int(head)).to_numpy(float)
        t = x[:, 0].astype(np.int64)
        t = np.where(t > 10**14, t // 1000, t)
        ix = (t - T0 + HOUR // 2) // HOUR          # platba připadá na začátek hodiny ix
        ok = (ix >= 0) & (ix < n)
        np.add.at(out, ix[ok], x[ok, 2])
        seen[ix[ok]] = True
    return pair, np.where(seen, out, np.nan)


def main():
    forget()
    keys = json.loads((ROOT / "keys92.json").read_text())
    files = {"klines": {}, "fundingRate": {}}
    for k in keys:
        kind, name = k.split("/")[4], Path(k).name
        files[kind].setdefault(name.split("-")[0], []).append(ROOT / "perp" / kind / name)
    spots = set(json.loads((ROOT / "USDT-names.json").read_text()))
    jobs = [(p, sorted(v)) for p, v in sorted(files["klines"].items()) if tradable(p[:-4]) and p in files["fundingRate"]]
    names, scale, cube, rates = [], [], [], []
    with ProcessPoolExecutor(4) as ex:
        bars = ex.map(one, jobs, chunksize=4)
        pays = ex.map(funding, [(p, sorted(files["fundingRate"][p])) for p, _ in jobs], chunksize=8)
        for (pair, a), (_, f) in zip(bars, pays):
            if a is None:
                continue
            name, s = spot_name(pair[:-4], spots)
            if name in names:
                print("dvojí název", pair, name)
                name = pair[:-4]
            if s != 1.0:
                a[:, :4] /= s                       # cena za jednu minci
                a[:, 4] *= s
            names.append(name); scale.append(s); cube.append(a); rates.append(f)
    cube, rates = np.stack(cube, 1), np.stack(rates, 1)
    cut = (HOLDOUT - T0) // HOUR
    # Konec posledního měsíčního archivu sazeb. Bez zkrácení by všechny kontrakty vypadaly jako zrušené.
    month = max(Path(k).stem[-7:] for k in keys if "/fundingRate/BTCUSDT/" in k)
    last = (int((pd.Timestamp(month + "-01", tz="UTC") + pd.DateOffset(months=1)).timestamp() * 1000) - T0) // HOUR
    cube, rates = cube[:last], rates[:last]
    for label, end in (("dev", cut), ("full", None)):
        if label in LABELS:
            np.save(ROOT / f"PERP-{label}.npy", cube[:end])
            np.save(ROOT / f"RATE-{label}.npy", rates[:end])
    (ROOT / "PERP-names.json").write_text(json.dumps(names))
    print(len(names), cube.shape, "sazby", int(np.isfinite(rates).sum()), "násobky", sum(s != 1 for s in scale))


if __name__ == "__main__":
    main()
