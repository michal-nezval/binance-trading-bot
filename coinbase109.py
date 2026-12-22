"""Signál z podílu Coinbase na obratu pro virtuální účty 94C a 97EU100C. Stejný výpočet jako open109.signal, pravidla v plan109-nova.json. Jen veřejná data bez klíče."""
import json, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import pandas as pd
import requests

URL = "https://api.exchange.coinbase.com/products"
DAY = 86_400_000
SPAN = 170                      # kolik dní zpět: 90 dní vyhlazení, 7 a 56 dní okna a rezerva
SHARE, GAP = .25, .2            # podíl signálu ve skóre a rozdíl cen, od kterého jde o jinou minci
LIMIT, LOST = 120, 6            # nejdéle kolik vteřin se čte a po kolika neúspěších se přestane, ochrana účtu nesmí čekat
HOLD = 7                        # kolik dní po výpadku Coinbase platí poslední známý signál, potom mince nemají názor
OTHER = {"POL": "MATIC", "RENDER": "RNDR", "S": "FTM", "BEAMX": "BEAM", "LUNA2": "LUNA", "TOMO": "VIC", "RONIN": "RON", "NEIROETH": "NEIRO", "XEC": "BCHA", "LUNC": "LUNA", "LUNA": "WLUNA"}
HTTP, KNOWN = requests.Session(), {}


def ask(coin, first, end):
    """{začátek dne v ms: [závěrečná cena, obrat v USD]} pro dny [first, end). Prázdné, když Coinbase pár nezná, None při chybě."""
    iso = lambda ms: pd.Timestamp(ms, unit="ms").strftime("%Y-%m-%dT%H:%M:%SZ")
    for wait in (2, None):
        try:
            r = HTTP.get(f"{URL}/{coin}-USD/candles", params=dict(granularity=86400, start=iso(first), end=iso(end - DAY)), timeout=10, headers={"User-Agent": "paper-bot"})
            if r.status_code == 404:
                return {}
            r.raise_for_status()
            time.sleep(.45)                                     # čtyři vlákna, nejvýš asi osm požadavků za sekundu
            return {int(t) * 1000: [float(close), float(volume) * (high + low + close) / 3] for t, low, high, _, close, volume in r.json()}
        except (requests.RequestException, ValueError, TypeError):
            if wait:
                time.sleep(wait)
    return None


def read(coins, first, end):
    """Svíčky více mincí najednou. Při výpadku skončí brzy a vrátí, co stihlo."""
    until, lost = time.monotonic() + LIMIT, []

    def one(coin):
        if len(lost) >= LOST or time.monotonic() > until:
            return None
        x = ask(coin, first, end)
        if x and end - DAY not in x and end - 2 * DAY in x:     # včerejší svíčka ještě chybí, jiná adresa obejde mezipaměť
            x = ask(coin, first + DAY, end) or x
        if x is None:
            lost.append(coin)
        return x

    with ThreadPoolExecutor(4) as pool:
        return dict(zip(coins, pool.map(one, coins)))


def candles(coins, day, store=None):
    """Denní svíčky mincí do dne `day`. `store` je soubor s posledními známými daty, se kterým bot při výpadku rozhodne včas.

    Bez něj (účty v cloudu) výpadek rozhodnutí odloží na příští spuštění."""
    if store and store.exists() and not KNOWN:
        try:
            KNOWN.update({c: (0, {int(t): v for t, v in x.items()}) for c, x in json.loads(store.read_text(encoding="utf-8")).items()})
        except ValueError:                                      # soubor nedopsaný po výpadku proudu, načte se znovu
            pass
    wanted = sorted(set(coins) | {OTHER[c] for c in coins if c in OTHER})
    missing = [c for c in wanted if KNOWN.get(c, (0,))[0] < day]        # každá mince se čte jednou za den rozhodnutí
    # Při dohánění minulých dnů se čte rovnou do dneška, ať se burza neptá na každý den zvlášť. Pozdější svíčky se na konci odříznou.
    first, end = day - SPAN * DAY, max(day, min(int(time.time() * 1000) // DAY * DAY, day + (300 - SPAN) * DAY))
    got = read(missing, first, end)
    KNOWN.update({c: (end, {t: v for t, v in (KNOWN.get(c, (0, {}))[1] | x).items() if t >= first}) for c, x in got.items() if x is not None})
    lost = [c for c, x in got.items() if x is None]
    if lost and store is None:
        raise OSError(f"Coinbase neodpověděla pro {len(lost)} mincí, rozhodnutí počká na příští spuštění")
    if store and len(lost) < len(got):
        tmp = store.with_suffix(".tmp")
        tmp.write_text(json.dumps({c: x for c, (_, x) in KNOWN.items() if x}), encoding="utf-8")
        try:
            tmp.replace(store)
        except PermissionError:
            pass
    return {c: {t: v for s in (OTHER.get(c), c) if s in KNOWN for t, v in KNOWN[s][1].items() if t < day} for c in coins}


def surge(a, near=7, far=56):
    fresh = a.rolling(near, min_periods=near - 2).mean()
    return np.log(fresh / a.shift(near).rolling(far, min_periods=far // 2).mean())


def signal(p, coins, ok, quotes):
    """Očištěný růst podílu Coinbase, řádky a sloupce jako v tabulce bota. `ok` je koš 100 mincí."""
    at = (p.index - pd.Timedelta(days=1)).as_unit("ms").asi8            # řádek končící o půlnoci patří svíčce předchozího dne
    pick = lambda i: pd.DataFrame({j: [quotes.get(c, {}).get(t, (np.nan, np.nan))[i] for t in at] for j, c in enumerate(coins)}, dtype=float)
    price, usd = pick(0), pick(1)
    close, turnover = pd.DataFrame(p.close), pd.DataFrame(p.d["quote"]).where(lambda q: q > 0)
    ratio = close / price
    scale = 10 ** (3 * np.round(np.log10(ratio.median()) / 3))          # kontrakty na 1 000 nebo 1 000 000 mincí
    share = surge(usd.where(~((ratio / scale - 1).abs() > GAP)) / turnover).to_numpy().copy()
    count = usd.notna().sum(axis=1)
    out_of_order = (count < count.rolling(8, min_periods=1).max() / 2).to_numpy()       # výpadek celé burzy, ne jednotlivých mincí
    good = pd.Series(np.where(out_of_order, np.nan, np.arange(len(share)))).ffill(limit=HOLD).to_numpy()
    for t in np.flatnonzero(out_of_order):
        share[t] = share[int(good[t])] if np.isfinite(good[t]) else np.nan
    log, out = np.log(close), np.full(ok.shape, np.nan)
    known = np.array([log.diff(7), log.diff(30), surge(turnover)])
    for t in np.flatnonzero(ok.any(1)):
        k = ok[t] & np.isfinite(share[t]) & np.isfinite(known[:, t]).all(0)
        if k.sum() < 15:
            continue
        r = lambda v: (pd.Series(v[k]).rank().to_numpy() - .5) / k.sum() - .5
        z = np.column_stack([np.ones(k.sum())] + [r(v) for v in known[:, t]])
        y = r(share[t])
        out[t, k] = y - z @ np.linalg.lstsq(z, y, rcond=None)[0]
    return out
