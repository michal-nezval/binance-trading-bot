"""Ceny, sazby, dostupnost a nejmenší pokyny Krakenu pro účty 97EU a 97EU100. Pravidla v PLAN105.md. Jen veřejná data bez klíče.

Signál počítá bot z archivu Binance, tahle třída jen vymění burzu, na které se obchoduje. Jednotky zůstávají v kontraktech Binance.
"""
import concurrent.futures as cf
import json
from pathlib import Path
import numpy as np
import pandas as pd
import bot94 as b
from kraken102 import API, CHART, RENAMED, ask

HOUR, DAY = b.HOUR, b.DAY
FLOOR, BASE, SLOPE, CAREFUL = 1e5, 5.5953, -.30586, 1.5     # přímka skluzu z měření 22. 12. 2026
SOON = 3 * DAY                                              # tolik před ohlášeným koncem kontraktu se pozice zavře a nová neotevře
SPAN = 122                                                  # dní historie obratu: 90 na vyhlazení a 30 na medián


def ends():
    """Kontrakty, jejichž konec Kraken ohlásil: {kontrakt: čas v ms}. Seznam se doplňuje ručně z jeho stránky."""
    file = Path(__file__).resolve().parent / "kraken-konce.json"
    return {k: int(pd.Timestamp(v).timestamp() * 1000) for k, v in json.loads(file.read_text(encoding="utf-8"))["konce"].items()}


class Kraken:
    def __init__(self, archive):
        self.a = archive
        listed = {i["symbol"]: 10.0 ** -i["contractValueTradePrecision"] for i in ask(API + "instruments")["instruments"] if i["tradeable"]}
        spots = set(archive.spot)
        self.t0, self.until = b_ms(archive.first) - SPAN * DAY, b_ms(archive.end)
        n, jobs = (self.until - self.t0) // HOUR, {}
        for s in archive.rates:
            base = s[:-4]
            plain = b.spot_base(base, spots) or base
            for alias in RENAMED.get(plain, (plain,)):
                if f"PF_{alias}USD" in listed:
                    jobs[s] = f"PF_{alias}USD", scale(base, plain)
                    break
        self.ends = ends()
        self.mine, self.jobs = list(jobs), jobs             # {kontrakt Binance: (kontrakt Krakenu, násobek)}
        self.lot = {s: listed[symbol] / factor for s, (symbol, factor) in jobs.items()}     # nejmenší pokyn v jednotkách Binance
        self.at = {s: j for j, s in enumerate(self.mine)}
        self.bars, self.rate = np.full((n, len(jobs), 4), np.nan), np.full((n, len(jobs)), np.nan)    # střed, close, obrat USD, —
        with cf.ThreadPoolExecutor(6) as ex:
            for j, (c, f) in enumerate(ex.map(lambda v: self.load(*v), jobs.values())):
                for at, mid, close, usd in c:
                    i = (at - self.t0) // HOUR
                    if 0 <= i < n and usd > 0:
                        self.bars[i, j, :3] = mid, close, usd
                for at, r in f:
                    i = (at - self.t0) // HOUR
                    if 0 <= i < n:
                        self.rate[i, j] = r
        if len(jobs) < 40 or np.isfinite(self.bars[-24:, :, 1]).any(0).sum() < 40:
            raise ValueError("Kraken nevrátil dost dat")
        self.last = pd.DataFrame(self.bars[..., 1]).ffill().to_numpy()
        day = np.nan_to_num(self.bars[..., 2]).reshape(n // 24, 24, -1).sum(1)
        self.median = pd.DataFrame(day).rolling(30).median().to_numpy()
        self.open = (np.nan_to_num(self.median) > FLOOR) & (day > 0)       # řádek d: den končící v t0 + (d+1) dní

    def load(self, symbol, factor):
        rows, at = [], self.t0 // 1000
        while at < self.until // 1000:
            x = ask(f"{CHART}{symbol}/1h", **{"from": at, "to": self.until // 1000 - 1}) or {}
            c = x.get("candles") or []
            for i in c:
                o, h, l, k, q = (float(i[z]) for z in ("open", "high", "low", "close", "volume"))
                rows.append((i["time"], (o + h + l + k) / 4 * factor, k * factor, q * k))
            if not c or not x.get("more_candles"):
                break
            at = c[-1]["time"] // 1000 + 3600
        paid = (ask(API + "historical-funding-rates", symbol=symbol) or {}).get("rates", [])
        return rows, [(int(pd.Timestamp(i["timestamp"]).timestamp() * 1000), i["relativeFundingRate"]) for i in paid]

    def __getattr__(self, name):
        return getattr(self.__dict__["a"], name)            # vše ostatní beze změny z archivu Binance

    @property
    def clock(self):
        return self.a.clock

    @clock.setter
    def clock(self, v):
        self.a.clock = v

    def h(self, at=None):
        """Dvě role: ptá-li se bot na archiv Binance, odpovídá archiv."""
        return self.a.h(at)

    def i(self, at=None):
        return ((self.clock if at is None else at) - self.t0) // HOUR

    def contracts(self):
        """Seznam z Binance, nejmenší pokyn a jeho krok z Krakenu."""
        out = dict(self.a.contracts())
        for s in out.keys() & self.lot.keys():
            price = np.nan_to_num(self.last[self.i() - 1, self.at[s]])
            out[s] = dict(out[s], step=self.lot[s], minimum=self.lot[s] * price)
        return out

    def allow(self, symbols, day, rows=90):
        """Co šlo na Krakenu obchodovat na konci každého z posledních `rows` dní."""
        d = (day - self.t0) // DAY
        out = np.zeros((rows, len(symbols)), bool)
        for j, s in enumerate(symbols):
            if s in self.at:
                out[:, j] = self.open[d - rows:d, self.at[s]]
                end = self.ends.get(self.jobs[s][0])
                if end:                                         # řádek r patří rozhodnutí v čase day - (rows - 1 - r) dní
                    out[day - np.arange(rows - 1, -1, -1) * DAY >= end - SOON, j] = False
        return out

    def marks(self):
        """BTC z Binance kvůli srovnání s držením BTC, držené mince z Krakenu."""
        out = dict(self.a.marks())
        for s, j in self.at.items():
            v = self.last[self.i() - 1, j]
            if v > 0:
                out[s] = float(v)
        return out

    def paid(self, s, start, end):
        if s not in self.at:                                    # minci, kterou Kraken zrušil, vypořádá nejbližší obměna
            return []
        j, out = self.at[s], []
        for i in range(max(self.i(start), 1), self.i(end) + 1):
            if i < len(self.rate) and np.isfinite(self.rate[i, j]) and start <= self.t0 + i * HOUR <= end:
                out.append((self.t0 + i * HOUR, float(self.rate[i, j]), float(np.nan_to_num(self.last[i - 1, j]))))
        return out

    def slip(self, j):
        q = np.nan_to_num(self.median[(self.clock - self.t0) // DAY - 1, j])
        return CAREFUL * float(np.exp(BASE + SLOPE * np.log(max(q, 1e3)))) / 1e4

    def half(self, s):
        """Odhad polovičního rozpětí mince."""
        return self.slip(self.at[s]) if s in self.at else .02

    def book(self, s):
        if s not in self.at:
            price = self.a.marks().get(s)
            if not price:
                raise OSError("mince není na Krakenu ani na Binance")
            return [(price * .98, 1e18)], [(price * 1.02, 1e18)]
        i, j = self.i(), self.at[s]
        price, slip = self.bars[i, j, 0], self.slip(j)
        if not price > 0:
            if np.isfinite(self.bars[max(i - 72, 0):i, j, 1]).any():
                raise OSError("v této hodině se neobchodovalo")     # bot to zkusí v dalším průchodu
            price, slip = self.last[i - 1, j], .02                  # tři dny bez obchodu, vypořádání se srážkou 2 %
        return [(price * (1 - slip), 1e18)], [(price * (1 + slip), 1e18)]


def b_ms(d):
    return int(pd.Timestamp(d).tz_localize("UTC").timestamp() * 1000)


def scale(base, plain):
    """Kolik mincí je v kontraktu Binance (1000PEPE = 1000)."""
    head = base[:-len(plain)] if base != plain else ""
    return {"": 1.0, "1000": 1e3, "1M": 1e6, "1000000": 1e6}[head]
