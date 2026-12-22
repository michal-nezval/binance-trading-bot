"""Nová data pokusu 95: otevřené pozice, tok obchodů, prémie a minutové ceny po rozhodnutí. Jen veřejný archiv Binance.

    python data95.py flows|premium|metrics|minutes [--label dev]

Vývojové tabulky končí 31. 12. 2024. Období od ledna 2025 (`--label full`) se stahuje až po zmrazení pravidel.
Archivy se neukládají, čtou se rovnou do tabulek. Obsah se ověřuje proti MD5 z výpisu úložiště.
Řádky tabulek jsou hodiny od `start`, sloupce odpovídají `names`.
"""
import argparse, concurrent.futures as cf, hashlib, io, json, re, urllib.parse, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from data91 import BUCKET, ROOT, get
from panel91 import HOUR, T0

LAB = ROOT.parent / "lab95"
SPAN = {"dev": ("2019-09-01", "2025-01-01"), "full": ("2024-10-01", "2026-12-01")}
START = {"metrics": "2020-09-01", "minutes": "2020-12-01", "premium": "2020-01-01"}
METRICS = ("oi", "oi_usd", "top_count", "top_size", "crowd", "taker")
MINUTES = 120
hours = lambda a, b: int((pd.Timestamp(b) - pd.Timestamp(a)) / pd.Timedelta(hours=1))


def tagged(prefix, start, end):
    """Soubory složky s otiskem MD5, jen dny nebo měsíce z období [start, end)."""
    marker, out = "", []
    while True:
        x = get(f"{BUCKET}?{urllib.parse.urlencode(dict(prefix=prefix, marker=marker))}").decode()
        found = re.findall(r"<Key>(.*?)</Key>.*?<ETag>&quot;(.*?)&quot;</ETag>", x, re.S)
        out += found
        if "<IsTruncated>true" not in x:
            break
        marker = found[-1][0]
    day = lambda k: re.search(r"(\d{4}-\d\d(?:-\d\d)?)\.zip$", k)
    return [(k, tag) for k, tag in out if day(k) and str(start)[:len(day(k)[1])] <= day(k)[1] <= str(pd.Timestamp(end) - pd.Timedelta(days=1))[:len(day(k)[1])]]


def rows(key, tag, cols):
    body = get(f"{BUCKET}/{urllib.parse.quote(key)}")
    if "-" not in tag and hashlib.md5(body).hexdigest() != tag:
        raise ValueError("otisk " + key)
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        raw = z.read(z.namelist()[0])
    if not raw:
        return None
    return pd.read_csv(io.BytesIO(raw), header=None, skiprows=int(not raw[:1].isdigit()), usecols=cols)


def stamp(v):
    v = np.asarray(v).astype(np.int64)
    return np.where(v > 10**14, v // 1000, v)


def contracts(label):
    """Kontrakty, které se někdy dostaly mezi 120 nejobchodovanějších, s názvem v archivu."""
    import cross93 as x
    keys = json.loads((ROOT / "keys92.json").read_text())
    from panel92 import spot_name
    spots = set(json.loads((ROOT / "USDT-names.json").read_text()))
    pairs = sorted({Path(k).name.split("-")[0] for k in keys if "/klines/" in k})
    known = {}
    for p in pairs:
        known.setdefault(spot_name(p[:-4], spots)[0], p)
        known.setdefault(p[:-4], p)
    names = x.Panel(label).names
    return names, [known[a] for a in names]


def metrics(job):
    pair, start, end = job
    n, out = hours(start, end), None
    base = int(pd.Timestamp(start, tz="UTC").timestamp() * 1000)
    files = tagged(f"data/futures/um/daily/metrics/{pair}/", start, end)
    out = np.full((n, len(METRICS)), np.nan, np.float32)

    def one(f):
        v = rows(*f, cols=[0, 2, 3, 4, 5, 6, 7])
        return None if v is None else (pd.to_datetime(v[0]).astype("datetime64[ms]").astype("int64").to_numpy(), v.iloc[:, 1:].apply(pd.to_numeric, errors="coerce").to_numpy(float))
    with cf.ThreadPoolExecutor(24) as ex:
        for r in ex.map(one, files):
            if r is None:
                continue
            at, v = r
            order = np.argsort(at, kind="stable")
            at, v = at[order], v[order]
            v[v == 0] = np.nan
            i = (at - 1 - base) // HOUR             # hodnota v 01:00 uzavírá hodinu 0
            for k in np.unique(i[(i >= 0) & (i < n)]):
                w = v[i == k]
                last = [c[~np.isnan(c)][-1] if (~np.isnan(c)).any() else np.nan for c in w.T[:5]]
                t = w[:, 5]
                out[k] = last + [np.exp(np.nanmean(np.log(t))) if (~np.isnan(t)).any() else np.nan]
    return pair, len(files), out


def premium(job):
    pair, start, end = job
    n, base = hours(start, end), int(pd.Timestamp(start, tz="UTC").timestamp() * 1000)
    files = tagged(f"data/futures/um/monthly/premiumIndexKlines/{pair}/1h/", start, end)
    out = np.full((n, 2), np.nan, np.float32)       # zavírací a střední prémie hodiny
    with cf.ThreadPoolExecutor(8) as ex:
        for v in ex.map(lambda f: rows(*f, cols=[0, 1, 2, 3, 4]), files):
            if v is not None:
                i = (stamp(v[0]) - base) // HOUR
                ok = (i >= 0) & (i < n)
                out[i[ok]] = np.stack([v[4], v[[1, 2, 3, 4]].mean(axis=1)], 1)[ok]
    return pair, len(files), out


def minutes(job):
    """První dvě hodiny každého dne po minutách: open, high, low, close, základ, obrat, tržní nákupy v základu."""
    pair, start, end = job
    days, base = hours(start, end) // 24, int(pd.Timestamp(start, tz="UTC").timestamp() * 1000)
    files = tagged(f"data/futures/um/monthly/klines/{pair}/1m/", start, end)
    out = np.full((days, MINUTES, 7), np.nan, np.float32)
    with cf.ThreadPoolExecutor(4) as ex:
        for v in ex.map(lambda f: rows(*f, cols=[0, 1, 2, 3, 4, 5, 7, 9]), files):
            if v is None:
                continue
            m = (stamp(v[0]) - base) // 60_000
            d, k = m // 1440, m % 1440
            ok = (d >= 0) & (d < days) & (k < MINUTES)
            out[d[ok], k[ok]] = v.iloc[:, 1:].to_numpy(np.float32)[ok]
    return pair, len(files), out


def flow(job):
    """Obrat, tržní nákupy a počet obchodů po hodinách z už stažených archivů."""
    pair, paths, start, end = job
    n, base = hours(start, end), int(pd.Timestamp(start, tz="UTC").timestamp() * 1000)
    out = np.full((n, 3), np.nan, np.float32)
    for p in paths:
        with zipfile.ZipFile(p) as z:
            raw = z.read(z.namelist()[0])
        if raw:
            v = pd.read_csv(io.BytesIO(raw), header=None, skiprows=int(not raw[:1].isdigit()), usecols=[0, 7, 8, 10]).to_numpy(float)
            i = (stamp(v[:, 0]) - base) // HOUR
            ok = (i >= 0) & (i < n) & (v[:, 1] > 0)
            out[i[ok]] = v[ok][:, [1, 3, 2]]
    return pair, len(paths), out


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("kind", choices=("flows", "premium", "metrics", "minutes"))
    a.add_argument("--label", default="dev", choices=tuple(SPAN))
    a.add_argument("--workers", type=int, default=4)
    a = a.parse_args()
    LAB.mkdir(exist_ok=True)
    start, end = SPAN[a.label]
    if a.label == "dev":
        start = START.get(a.kind, start)
    names, pairs = contracts(a.label)
    if a.kind == "flows":
        months = lambda ps: sorted(p for p in ps if start[:7] <= re.search(r"-1h-(\d{4}-\d\d)", p.name)[1] < end[:7])
        perp = {q: months((ROOT / "perp" / "klines").glob(q + "-1h-*.zip")) for q in pairs}
        spot = {n: months((ROOT / "zip").glob(n + "USDT-1h-????-??.zip")) for n in names}
        sets = {"flow-perp": [(q, perp[q], start, end) for q in pairs], "flow-spot": [(n, spot[n], start, end) for n in names]}
        work = flow
    else:
        sets, work = {a.kind: [(q, start, end) for q in pairs]}, globals()[a.kind]
    for title, jobs in sets.items():
        table, files = None, 0
        with cf.ProcessPoolExecutor(a.workers) as ex:
            for j, (pair, n, out) in enumerate(ex.map(work, jobs)):
                if table is None:
                    table = np.lib.format.open_memmap(LAB / f"{title}-{a.label}.part.npy", "w+", np.float32, (out.shape[0], len(jobs), *out.shape[1:]))
                table[:, j] = out
                files += n
                if j % 40 == 0:
                    print(title, j, len(jobs), files, flush=True)
        table.flush()
        (LAB / f"{title}-{a.label}.part.npy").replace(LAB / f"{title}-{a.label}.npy")
        (LAB / f"{title}-{a.label}.json").write_text(json.dumps(dict(start=start, end=end, names=names, pairs=pairs)))
        print(title, table.shape, "souborů", files, "vyplněno", round(float(np.isfinite(table[..., 0]).mean()), 3), flush=True)


if __name__ == "__main__":
    main()
