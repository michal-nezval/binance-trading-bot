"""Zmrazený bot 93 na prosinci 2026, který výzkum ani oprava koše neviděly. Jedno otevření, bez úprav pravidel.

    python december93.py --download   denní archivy cen a prémiového indexu
    python december93.py --check      přesnost odhadu financování na listopadu (skutečné sazby jsou známé)
    python december93.py --open       běh bota od 1. do 20. prosince

Měsíční archiv sazeb za prosinec ještě nevyšel. Sazby se proto počítají podle vzorce Binance z minutového prémiového indexu:
F = [P + clamp(I - P, -0,05 %, 0,05 %)] / (8 / N), P je průměr vážený časem, I = 0,01 %, N je počet hodin mezi platbami.
"""
import concurrent.futures as cf, io, json, sys, tempfile, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
import bot93 as b
import trend91 as t
from archive_api93 import Archive, T0
from data91 import BUCKET, get, listing
from panel91 import tradable
from panel92 import spot_name
import hashlib

BOX = t.ROOT / "december"
# Archiv za 21. prosince byl při otevření neúplný (11 kontraktů bez souboru), proto končíme posledním úplným dnem.
FIRST, LAST = pd.Timestamp("2026-12-01"), pd.Timestamp("2026-12-21")
HOUR = b.HOUR
ms = lambda d: int(pd.Timestamp(d).tz_localize("UTC").timestamp() * 1000)


def pairs():
    """Kontrakty živé na konci listopadu: jméno v tabulkách, název na burze, násobek ceny, hodiny mezi platbami."""
    names, cube = t.load("PERP", "full")
    rate = np.load(t.ROOT / "RATE-full.npy", mmap_mode="r")
    spots = set(json.loads((t.ROOT / "USDT-names.json").read_text()))
    keys = json.loads((t.ROOT / "keys92.json").read_text())
    live = {k.split("/")[5] for k in keys if "/klines/" in k and k.endswith("2026-11.zip")}
    alive = ~np.isnan(np.asarray(cube[-24:, :, t.C])).all(0)
    tail = np.isfinite(np.asarray(rate[-24 * 7:]))
    out = {}
    for pair in sorted(live):
        name, scale = spot_name(pair[:-4], spots)
        if not tradable(pair[:-4]) or name not in names or not alive[names.index(name)]:
            continue
        at = np.flatnonzero(tail[:, names.index(name)])
        out[name] = (pair, scale, int(np.median(np.diff(at))) if len(at) > 2 else 8)
    return out


def fetch(key):
    kind, name = key.split("/")[4], key.split("/")[-1]
    out = BOX / kind / name
    if not out.exists():
        want = get(f"{BUCKET}/{key}.CHECKSUM").decode().split()[0]
        body = get(f"{BUCKET}/{key}")
        if hashlib.sha256(body).hexdigest() != want:
            raise ValueError("kontrolní součet " + key)
        out.write_bytes(body)


def download():
    use = pairs()
    for kind in ("klines", "premiumIndexKlines"):
        (BOX / kind).mkdir(parents=True, exist_ok=True)
    asks = [f"data/futures/um/daily/klines/{p}/1h/{p}-1h-2026-12" for p, _, _ in use.values()]
    asks += [f"data/futures/um/daily/premiumIndexKlines/{p}/1m/{p}-1m-2026-{m}" for p, _, _ in use.values() for m in ("12", "11-2", "11-30")]
    bad = []
    with cf.ThreadPoolExecutor(64) as ex:
        keys = [k for r in ex.map(listing, asks) for k in r[1] if k.endswith(".zip")]
        for key, job in [(k, ex.submit(fetch, k)) for k in keys]:
            try:
                job.result()
            except Exception as e:
                bad.append((key, str(e)))
    print("kontraktů", len(use), "souborů", len(keys), "chyb", len(bad), bad[:3])


def table(kind, pair, cols):
    rows = []
    for f in sorted((BOX / kind).glob(f"{pair}-1*.zip")):
        with zipfile.ZipFile(f) as z:
            raw = z.read(z.namelist()[0])
        if raw:
            rows.append(pd.read_csv(io.BytesIO(raw), header=None, skiprows=int(raw[:9].lower().startswith(b"open_time")), usecols=cols).to_numpy(float))
    return np.concatenate(rows) if rows else np.zeros((0, len(cols)))


def estimate(pair, every, start, end):
    """Odhad sazeb {začátek hodiny: sazba} pro platby v intervalu [start, end)."""
    x = table("premiumIndexKlines", pair, [0, 1, 4])
    v = pd.Series((x[:, 1] + x[:, 2]) / 2, x[:, 0].astype("i8"))
    v = v[~v.index.duplicated()].sort_index()
    out = {}
    for at in range(start, end, HOUR):
        if at // HOUR % every:
            continue
        w = v.loc[at - every * HOUR:at - 1]
        if len(w) >= every * 50:
            p = np.average(w, weights=(w.index - (at - every * HOUR)) / 60_000 + 1)
            out[at] = (p + np.clip(.0001 - p, -.0005, .0005)) * every / 8
    return out


def check():
    use, (names, cube) = pairs(), t.load("PERP", "full")
    rate = np.load(t.ROOT / "RATE-full.npy", mmap_mode="r")
    est, real = [], []
    for name, (pair, _, every) in use.items():
        j = names.index(name)
        for at, f in estimate(pair, every, ms("2026-11-21 08:00"), ms(FIRST)).items():
            r = rate[(at - T0) // HOUR, j]
            if np.isfinite(r):
                est.append(f); real.append(r)
    e, r = np.array(est), np.array(real)
    print("plateb", len(e), "kontraktů", len(use), "korelace", np.corrcoef(e, r)[0, 1].round(4), "střední chyba v bp", (np.abs(e - r).mean() * 1e4).round(3), "průměr odhad/skutečnost v bp", (e.mean() * 1e4).round(3), (r.mean() * 1e4).round(3), "střední |sazba|", (np.abs(r).mean() * 1e4).round(3))


class December(Archive):
    def __init__(self, slip):
        super().__init__(slip)
        n = (ms(LAST) - ms(FIRST)) // HOUR
        base = len(self.cube)
        assert T0 + base * HOUR == ms(FIRST)
        more, pay = np.full((n, len(self.names), 6), np.nan, np.float32), np.full((n, len(self.names)), np.nan, np.float32)
        for name, (pair, scale, every) in pairs().items():
            j = self.names.index(name)
            x = table("klines", pair, [0, 1, 2, 3, 4, 5, 7])
            i = (x[:, 0].astype("i8") - ms(FIRST)) // HOUR
            ok = (i >= 0) & (i < n) & (x[:, 6] > 0)
            x = x[ok]
            x[:, 1:5] /= scale
            x[:, 5] *= scale
            more[i[ok], j] = x[:, 1:]
            for at, f in estimate(pair, every, ms(FIRST), ms(LAST)).items():
                pay[(at - ms(FIRST)) // HOUR, j] = f
        old = np.load(t.ROOT / "RATE-full.npy", mmap_mode="r")
        self.cube, self.rate = np.concatenate([self.cube, more]), np.concatenate([old, pay])


def run(slip, label):
    api = December(slip)
    with tempfile.TemporaryDirectory() as d:
        bot = b.Bot(api, Path(d) / "data", Path(d) / "report")
        line = {}
        for day in pd.date_range(FIRST, LAST - pd.Timedelta(days=1)):
            for hour in range(0, 24, 4):
                api.clock = ms(day) + hour * HOUR + 180_000
                s = bot.step()
                if hour == 0:
                    line[day] = s["equity"]
        api.clock = ms(LAST) + 60_000           # poslední ocenění bez další obměny
        s = bot.step()
        line[LAST] = s["equity"]
        e = pd.Series(line)
        eq = pd.read_csv(Path(d) / "data" / "equity.csv")
        tr = pd.read_csv(Path(d) / "data" / "trades.csv")
    r = e.pct_change().dropna()
    out = dict(varianta=label, vysledek=round(s["equity"] / b.CAPITAL - 1, 4), propad=round(float((1 - eq.equity / eq.equity.cummax().clip(lower=b.CAPITAL)).max()), 4), obchodu=len(tr), dnu_s_obchodem=int(tr.utc.str[:10].nunique()),
               plus_dnu=int((e.diff().dropna() > 0).sum()), bez_tri_nejlepsich=round(float(np.prod(1 + np.sort(r)[:-3]) - 1), 4), poplatky=round(-s["fees"], 2), skluz=round(-s["slippage"], 2), financovani=round(s["funding"], 2),
               btc=round(eq.btc.iloc[-1] / eq.btc.iloc[0] - 1, 4), pozic=len(s["units"]))
    return out, e


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    if "--check" in sys.argv:
        check()
    if "--open" in sys.argv:
        with cf.ProcessPoolExecutor(2) as ex:
            got = list(ex.map(run, (.0005, .0015), ("skluz 0,05 %", "skluz 0,15 %")))
        for o, e in got:
            print(json.dumps(o, ensure_ascii=False))
        print(got[0][1].round(2).to_dict())
        (BOX / "result.json").write_text(json.dumps([o for o, _ in got], ensure_ascii=False, indent=1), encoding="utf-8")
