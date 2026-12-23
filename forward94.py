"""Průběžné virtuální účty bota 94, kontrolní verze 93, vyzyvatelů 97 a 99, rizikovější verze 94x2 účtů na cenách Krakenu 97EU a 97EU100 a účtů se signálem z Coinbase 94C a 97EU100C z veřejného archivu Binance, se zpožděním jednoho dne.

    python forward94.py --box ucet94
    python forward94.py --box data/forward94/prosinec --begin 2026-12-01     zpětné přehrání

Hodí se tam, kde živé futures API není dostupné. Kód bota je stejný jako naživo, jen ceny přicházejí z archivu.
Plnění: průměrná cena hodiny po rozhodnutí a skluz 0,05 %. Stav účtu zůstává ve složce --box, další spuštění pokračuje.
Sazby financování: měsíční archiv, a dokud nevyjde, výpočet z prémiového indexu podle vzorce Binance.
Místní tabulky výzkumu nepotřebuje. Na čistém stroji stáhne asi 260 MB, ke konci měsíce víc.
"""
import argparse, concurrent.futures as cf, hashlib, io, json, re, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
import bot94 as b
from data91 import BUCKET, get, listing
from panel91 import tradable

DAY, HOUR = b.DAY, b.HOUR
FUT = "data/futures/um/"
BEGIN = pd.Timestamp("2026-12-23")            # první rozhodnutí až po uložení pravidel do Gitu
LATER = {"97EU2C": pd.Timestamp("2026-12-24")}  # verze přidaná později začíná až dnem po uložení svých pravidel
SLIP = .0005
ms = lambda d: int(pd.Timestamp(d).tz_localize("UTC").timestamp() * 1000)
date = lambda key: re.search(r"(\d{4}-\d\d(?:-\d\d)?)\.zip$", key).group(1)


class Store:
    """Stahuje a čte archivy. Každý soubor ověří podle SHA-256 od Binance."""

    def __init__(self, folder):
        self.dir = Path(folder)
        self.dir.mkdir(parents=True, exist_ok=True)

    def path(self, key):
        return self.dir / (key.split("/")[4] + "-" + key.split("/")[-1])

    def fetch(self, key):
        out = self.path(key)
        if not out.exists():
            want = get(f"{BUCKET}/{key}.CHECKSUM").decode().split()[0]
            body = get(f"{BUCKET}/{key}")
            if hashlib.sha256(body).hexdigest() != want:
                raise ValueError("kontrolní součet " + key)
            tmp = out.with_suffix(".part")
            tmp.write_bytes(body)
            tmp.replace(out)

    def table(self, keys, cols):
        rows = []
        for k in keys:
            with zipfile.ZipFile(self.path(k)) as z:
                raw = z.read(z.namelist()[0])
            if raw:
                rows.append(pd.read_csv(io.BytesIO(raw), header=None, skiprows=int(not raw[:1].isdigit()), usecols=cols).to_numpy(float))
        x = np.concatenate(rows) if rows else np.zeros((0, len(cols)))
        x[:, 0] = np.where(x[:, 0] > 1e14, x[:, 0] // 1000, x[:, 0])
        return x


def cover(monthly, daily, start, end):
    """Měsíční soubory a za zbylé dny denní, jen pro období [start, end)."""
    months = {date(k): k for k in monthly}
    first, last = f"{start:%Y-%m-%d}", f"{end - pd.Timedelta(days=1):%Y-%m-%d}"
    out = [k for m, k in sorted(months.items()) if first[:7] <= m <= last[:7]]
    return out + sorted(k for k in daily if first <= date(k) <= last and date(k)[:7] not in months)


def complete(present, day, before, needed=True):
    """Den je úplný, když mají soubor všechny kontrakty z předchozího dne.

    Zrušený kontrakt soubor už nedostane. Stačí proto, když má skoro celý výběr i den další, nejpozději se čeká týden.
    Bez cen perpetualů (`needed`) se pokračovat nedá nikdy."""
    has = lambda k: present.get(f"{day + pd.Timedelta(days=k):%Y-%m-%d}", set())
    if needed and not has(0):
        return False
    return not before - has(0) or len(has(1)) >= .95 * len(before) or bool(has(7))


def basic(real, every):
    """Základní sazba za 8 hodin. Většina kontraktů má 0,01 %, BNB nulu. Pozná se podle toho, která hodnota v platbách převažuje."""
    last = np.array([r for _, r in real[-60:]])
    return 0.0 if (np.abs(last) < 1e-9).sum() > (np.abs(last - .0001 * every / 8) < 1e-9).sum() else .0001


def funding(rows, every, start, end, usual=.0001, last=None):
    """Sazby z minutového prémiového indexu: F = [P + clamp(I - P, ±0,05 %)] / (8 / N). Chybějící index nahradí poslední známá sazba."""
    v = pd.Series((rows[:, 1] + rows[:, 2]) / 2, rows[:, 0].astype("i8"))
    v = v[~v.index.duplicated()].sort_index()
    out = []
    for at in range(start, end, HOUR):
        if at // HOUR % every:
            continue
        w = v.loc[at - every * HOUR:at - 1]
        if len(w) >= every * 50:
            p = np.average(w, weights=(w.index - (at - every * HOUR)) / 60_000 + 1)
            last = float((p + np.clip(usual - p, -.0005, .0005)) * every / 8)
        if last is not None:
            out.append((at, last))
    return out


class Archive:
    """Stejné rozhraní jako `bot94.Binance`, čas určuje `clock`."""

    def __init__(self, store, first):
        self.clock = None
        pool = cf.ThreadPoolExecutor(48)
        names = lambda prefix: sorted(d.split("/")[-2] for d in listing(prefix)[0])
        spot = [p for p in names("data/spot/daily/klines/") if p.endswith(("USDT", "USDC"))]
        spots = {p[:-4] for p in spot}
        use = [p for p in names(FUT + "daily/klines/") if p.endswith("USDT") and tradable(p[:-4]) and b.spot_base(p[:-4], spots)]
        month = f"{first - pd.Timedelta(days=1):%Y-%m}"
        ask = lambda kind, span, p, tail="": f"{FUT}{span}/{kind}/{p}/" + ("" if kind == "fundingRate" else ("1h/" if kind == "klines" else "1m/")) + tail
        look = lambda prefixes: [[k for k in r[1] if k.endswith(".zip")] for r in pool.map(listing, prefixes)]
        monthly = dict(zip(use, look([ask("klines", "monthly", p) for p in use])))
        since = f"{first - pd.Timedelta(days=40):%Y-%m-%d}"
        # `marker` není potřeba, seznam jedné mince se vejde do několika stránek
        daily = {p: [k for k in v if date(k) >= since] for p, v in zip(use, look([ask("klines", "daily", p, f"{p}-1h-2") for p in use]))}
        paid = dict(zip(use, look([ask("fundingRate", "monthly", p) for p in use])))
        present = {}
        for p, v in daily.items():
            for k in v:
                present.setdefault(date(k), set()).add(p)
        # Minutové prémie a spotové páry vycházejí zvlášť. Bez nich by chyběly platby, nebo by se zdálo, že žádná mince nemá spot.
        def spread(files):
            out = {}
            for p, v in files.items():
                for k in v:
                    out.setdefault(date(k), set()).add(p)
            return out
        alive = [p for p in use if daily[p]]
        exist = dict(zip(alive, look([ask("premiumIndexKlines", "daily", p, f"{p}-1m-2") for p in alive])))
        exist = {p: [k for k in v if date(k) >= since] for p, v in exist.items()}
        base = {}
        for p in spot:
            base.setdefault(p[:-4], []).append(p)
        pairs = [p for a in sorted({b.spot_base(p[:-4], spots) for p in alive}) for p in base[a]]
        traded = dict(zip(pairs, look([f"data/spot/daily/klines/{p}/1h/{p}-1h-2" for p in pairs])))
        groups = [(present, True), (spread(exist), False), (spread(traded), False)]
        eve = f"{first - pd.Timedelta(days=1):%Y-%m-%d}"
        end, prev = first, [g.get(eve, set()) for g, _ in groups]
        while all(complete(g, end, q, needed) for (g, needed), q in zip(groups, prev)):
            prev = [g.get(f"{end:%Y-%m-%d}") or q for (g, _), q in zip(groups, prev)]
            end += pd.Timedelta(days=1)
        self.first, self.end = first, end           # poslední úplný den končí v `end`
        if end == first:
            return
        self.t0 = first - pd.Timedelta(days=b.HISTORY + 2)
        n = int((end - self.t0) / pd.Timedelta(hours=1))
        use = [p for p in use if any(date(k)[:7] >= month for k in monthly[p] + daily[p])]
        keys = {p: cover(monthly[p], daily[p], self.t0, end) for p in use}
        born = {p: (monthly[p] or daily[p])[:1] for p in use}
        list(pool.map(store.fetch, {k for p in use for k in keys[p] + born[p]}))
        self.names, self.base = use, ms(self.t0)
        self.cube, self.onboard = np.full((n, len(use), 6), np.nan), {}
        for j, p in enumerate(use):
            x = store.table(keys[p], [0, 1, 2, 3, 4, 5, 7])
            i = ((x[:, 0] - self.base) // HOUR).astype(int)
            ok = (i >= 0) & (i < n) & (x[:, 6] > 0)
            self.cube[i[ok], j] = x[ok, 1:]
            self.onboard[p] = int(store.table(born[p], [0])[0, 0])
        # Sazby jen pro kontrakty, které se mohou dostat do výběru
        days = np.nansum(self.cube[:n // 24 * 24, :, 5].reshape(n // 24, 24, -1), 1)
        near = days[-(int((end - first).days) + 32):]
        rank = (-near).argsort(1).argsort(1).min(0)
        self.rates = {}
        busy = [p for j, p in enumerate(use) if rank[j] < b.CANDIDATES + 40 or p == "BTCUSDT"]
        back = first - pd.Timedelta(days=62)
        known = {p: cover(paid[p], [], back, end) for p in busy}
        gap = {p: max([pd.Timestamp(date(k) + "-01") + pd.DateOffset(months=1) for k in known[p]], default=back) for p in busy}
        want = [(p, d) for p in busy for d in pd.date_range(gap[p] - pd.Timedelta(days=1), end - pd.Timedelta(days=1)) if d >= first - pd.Timedelta(days=32)]
        prem = {p: [] for p in busy}
        exist = {p: {date(k): k for k in exist.get(p, [])} for p in busy}
        for p, d in want:
            k = exist[p].get(f"{d:%Y-%m-%d}")
            if k:
                prem[p].append(k)
        list(pool.map(store.fetch, {k for v in (known, prem) for q in v.values() for k in q}))
        for p in busy:
            x = store.table(known[p], [0, 2])
            real = [((int(a) + HOUR // 2) // HOUR * HOUR, float(r)) for a, r in x]
            tail = np.diff([a for a, _ in real[-60:] if a >= real[-1][0] - 7 * DAY]) // HOUR if real else []
            every = int(np.median(tail)) if len(tail) else 4
            guess = funding(store.table(prem[p], [0, 1, 4]), every, ms(gap[p]), ms(end), basic(real, every), real[-1][1] if real else None)
            price = self.cube[:, use.index(p), 3]
            self.rates[p] = sorted(real + [(at, r) for at, r in guess if at <= self.base or not np.isnan(price[self.h(at) - 1])])
        self.spot = {}                              # první a poslední den páru, jednotlivý chybějící soubor mezi nimi nevadí
        for p, v in traded.items():
            if v:
                self.spot.setdefault(p[:-4], []).append((min(map(date, v)), max(map(date, v))))
        pool.shutdown()

    def h(self, at=None):
        return ((self.clock if at is None else at) - self.base) // HOUR

    def now(self):
        return self.clock

    def contracts(self):
        live = ~np.isnan(self.cube[self.h() - 24:self.h(), :, 3]).all(0) & ~np.isnan(self.cube[min(self.h(), len(self.cube) - 1), :, 3])
        return {p: dict(base=p[:-4], onboard=self.onboard[p], step=1e-9, minimum=5.0) for p, on in zip(self.names, live) if on and p in self.rates}

    def spot_bases(self):
        day = f"{pd.Timestamp(self.clock, unit='ms') - pd.Timedelta(days=1):%Y-%m-%d}"
        return {a for a, v in self.spot.items() if any(x <= day <= y for x, y in v)}

    def turnover(self):
        return dict(zip(self.names, np.nansum(self.cube[self.h() - 24:self.h(), :, 5], 0)))

    def days(self, p, end):
        x = self.cube[self.h(end) - b.HISTORY * 24:self.h(end), self.names.index(p)].reshape(b.HISTORY, 24, 6)
        return [(end - (b.HISTORY - i) * DAY, float(np.nanmax(d[:, 1])), float(d[~np.isnan(d[:, 3]), 3][-1]), float(np.nansum(d[:, 5])))
                for i, d in enumerate(x) if not np.isnan(d[:, 3]).all()]

    def funding(self, p, start, end):
        return [(at, r, float(np.nan_to_num(self.cube[self.h(at) - 1, self.names.index(p), 3]))) for at, r in self.rates[p] if start <= at <= end and self.h(at) >= 1]

    def marks(self):
        return {p: float(v) for p, v in zip(self.names, self.cube[self.h() - 1, :, 3]) if v > 0}

    def book(self, p):
        x = self.cube[self.h(), self.names.index(p)]
        price, slip = x[5] / x[4], SLIP * (2 if self.clock - self.onboard[p] < 30 * DAY else 1)     # nové kontrakty mají dvojnásobný skluz, verze 94 je neobchoduje
        return [(price * (1 - slip), 1e18)], [(price * (1 + slip), 1e18)]


def follow(api, box, version, first):
    """Dovede účet jedné verze od dne `first` na konec archivu."""
    bot = b.Bot(api, box, box, version)
    if hasattr(api, "bind"):
        api.bind(bot)
    if bot.s and bot.s["seen"] >= ms(api.end) or bot.s is None and first >= api.end:      # jiná verze má zpoždění a tahle už je hotová, nebo ještě nezačala
        return
    for day in pd.date_range(first, api.end - pd.Timedelta(days=1)):
        btc = api.cube[api.h(ms(day)):api.h(ms(day)) + 24, api.names.index("BTCUSDT"), 3]
        for hour in range(int(np.isnan(btc).argmin()), 24):     # bez půlnoční svíčky se rozhoduje v první hodině, která v archivu je
            at = ms(day) + hour * HOUR
            if bot.s is None or at + 180_000 > bot.s["seen"]:
                if hour == np.isnan(btc).argmin() or bot.s is None or any(t == at for p in bot.s["units"] for t, _ in api.rates[p][-3000:]):
                    api.clock = at + 180_000
                    bot.step()
    api.clock = ms(api.end) + 60_000            # ocenění na konci posledního úplného dne, bez další obměny
    s = bot.step()
    print(version, "do", api.end.date(), "| účet", round(s["equity"], 2), "| obchodů", s["trades"], "| pozic", len(s["units"]), "| financování", round(s["funding"], 2), flush=True)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--box", default=str(b.ROOT / "data" / "forward94" / "ucet"), help="složka se stavem účtu")
    a.add_argument("--zip", default=str(b.ROOT / "data" / "forward94" / "zip"), help="stažené archivy")
    a.add_argument("--begin", default=str(BEGIN.date()), help="první den nového účtu")
    a.add_argument("--versions", default="94,93,97,99,94x2,97EU,97EU100,94C,97EU100C,97EU2C")
    a = a.parse_args()
    # Každá verze pokračuje od svého posledního dne
    boxes = {v: Path(a.box) / v for v in a.versions.split(",")}
    fresh = lambda box: max(BEGIN, LATER.get(box.name, BEGIN)) if pd.Timestamp(a.begin) == BEGIN else pd.Timestamp(a.begin)
    begin = lambda box: pd.Timestamp(b.stamp(json.loads((box / "state.json").read_text(encoding="utf-8"))["seen"])[:10]) if (box / "state.json").exists() else fresh(box)
    first = min(map(begin, boxes.values()))
    api = Archive(Store(a.zip), first)
    if api.end == first:
        print("Archiv zatím nemá nový úplný den po", first.date())
        return
    kraken = both = None
    for version, box in boxes.items():
        try:
            if version == "97EU2C":
                from eu157 import Both
                both = both or Both(api, kraken)
                follow(both, box, version, begin(box))
            elif version.startswith("97EU"):
                from eu105 import Kraken
                kraken = kraken or Kraken(api)      # oba účty sdílejí stažené ceny
                follow(kraken, box, version, begin(box))
            else:
                follow(api, box, version, begin(box))
        except Exception as e:                      # vedlejší účet nesmí zastavit hlavní, zmeškané dny doplní příští spuštění
            if version == next(iter(boxes)):
                raise
            print("CHYBA verze", version, type(e).__name__, e, flush=True)


if __name__ == "__main__":
    main()
