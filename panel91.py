"""Sestaví denní a hodinové tabulky z archivu. Vývoj a kontrolní období ukládá odděleně."""
import io, json, os, sys, zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent / "data" / "trend91"
HOUR = 3_600_000
T0 = int(pd.Timestamp("2017-08-17", tz="UTC").timestamp() * 1000)
HOLDOUT = int(pd.Timestamp("2025-01-01", tz="UTC").timestamp() * 1000)
END = int(pd.Timestamp(os.environ.get("ARCHIVE_END", "2026-12-21"), tz="UTC").timestamp() * 1000)
LABELS = ("full",) if os.environ.get("ONLY_FULL") else ("dev", "full")      # k učení stačí celé období, šetří disk
STABLE = set("""USDC BUSD TUSD USDP PAX DAI FDUSD UST USTC SUSD USDS USDSB AEUR EURI EUR GBP AUD BIDR BKRW IDRT NGN RUB TRY UAH ZAR BRL
VAI BVND GYEN XUSD USD1 USDE BFUSD RLUSD USDD FRAX LUSD PAXG XAUT WBTC WBETH BETH BNSOL STETH USDT PYUSD MXN ARS COP CZK JPY PLN RON KGST U""".split())
FIELDS = ("open", "high", "low", "close", "base", "quote")


def tradable(base):
    if base in STABLE:
        return False
    if base.endswith(("UP", "DOWN", "BULL", "BEAR")) and base not in {"JUP", "SYRUP", "PUP", "UP"}:
        return False
    return True


def one(job):
    pair, paths = job
    n = (END - T0) // HOUR
    rows = []
    for p in paths:
        with zipfile.ZipFile(p) as z:
            raw = z.read(z.namelist()[0])
        if not raw:
            continue
        head = raw[:9].lower().startswith(b"open_time")
        x = pd.read_csv(io.BytesIO(raw), header=None, skiprows=int(head), usecols=[0, 1, 2, 3, 4, 5, 7]).to_numpy(float)
        rows.append(x)
    if not rows:
        return pair, None
    x = np.concatenate(rows)
    t = x[:, 0].astype(np.int64)
    t = np.where(t > 10**14, t // 1000, t)
    ix = (t - T0) // HOUR
    ok = (ix >= 0) & (ix < n) & ((t - T0) % HOUR == 0) & (x[:, 6] > 0)
    out = np.full((n, 6), np.nan, np.float32)
    out[ix[ok]] = x[ok][:, 1:]
    return pair, out


def forget():
    """Odvozené mezipaměti odkazují na pořadí sloupců, po novém sestavení by neplatily."""
    for pattern in ("panel-*.npz", "crypto93.npz", "weights9*.npz", "combine93.pkl", "neutral94-*.npz"):
        for f in ROOT.glob(pattern):
            f.unlink()


def main():
    forget()
    keys = json.loads((ROOT / "keys.json").read_text())
    files = {}
    for k in keys:
        name = Path(k).name
        files.setdefault(name.split("-")[0], []).append(ROOT / "zip" / name)
    for quote in ("USDT", "USDC"):
        jobs = [(p, sorted(v)) for p, v in sorted(files.items()) if p.endswith(quote) and tradable(p[:-4])]
        names, cube = [], []
        with ProcessPoolExecutor(4) as ex:
            for pair, a in ex.map(one, jobs, chunksize=4):
                if a is not None:
                    names.append(pair[:-4])
                    cube.append(a)
        cube = np.stack(cube, 1)
        cut = (HOLDOUT - T0) // HOUR
        for label, part in (("dev", cube[:cut]), ("full", cube)):
            if label in LABELS:
                np.save(ROOT / f"{quote}-{label}.npy", part)
        (ROOT / f"{quote}-names.json").write_text(json.dumps(names))
        print(quote, len(names), cube.shape, flush=True)


if __name__ == "__main__":
    main()
