"""Účet 97EU2C v cloudu: Kraken podle eu105.py a mince, které se tam neobchodují, na OKX X-Perps. Pravidla v PLAN157.md. Jen veřejná data bez klíče.

Hodinové ceny a vypořádané sazby jsou skutečné z OKX. Rozpětí je změřené jednou (okx-rozpeti.json), skutečné knihy čte jen bot v počítači (eu2_bot.py)."""
import concurrent.futures as cf
import json, time
from pathlib import Path
import numpy as np
import requests
import bot94 as b
import eu105 as e

API = "https://eea.okx.com/api/v5/"
NARROW, NEW, OTHER = 60.0, 3 * b.DAY, .1        # nejširší povolené rozpětí v bodech (mince bez změřeného rozpětí se neobchoduje), čekání po uvedení a rozdíl ceny proti Binance, od kterého jde o jinou minci
QUIET = 72 * b.HOUR                             # tak dlouho bez obchodu znamená vypořádání poslední cenou se srážkou 2 %
HTTP = requests.Session()


def ask(path, **query):
    for wait in (1, 3, 8, None):
        try:
            r = HTTP.get(API + path, params=query, timeout=20, headers={"User-Agent": "paper-bot"})
            if r.status_code == 200 and r.json().get("code") == "0":
                return r.json()["data"]
        except (requests.RequestException, ValueError):
            pass
        if wait:
            time.sleep(wait)
    raise OSError(f"OKX neodpovídá: {path}")


def coin(bars, rates, lot, half, since):
    """Údaje jedné mince z OKX. bars = {začátek hodiny, ve které se obchodovalo: (střed, závěr)}."""
    return dict(bars=bars, times=np.array(sorted(bars), dtype=np.int64), rates=rates, lot=lot, half=half, since=since)


class Both(e.Kraken):
    def __init__(self, archive, base=None):
        if base is None:
            super().__init__(archive)
        else:
            self.__dict__.update(base.__dict__)             # ceny Krakenu už stáhl účet 97EU
        self.wide = json.loads((Path(__file__).resolve().parent / "okx-rozpeti.json").read_text(encoding="utf-8"))["body"]
        spots, self.okx, self.bot, self.where, self.file, self.seen = set(archive.spot), {}, None, {}, None, {}
        live = {i["instFamily"].split("-")[0]: i for i in ask("public/instruments", instType="FUTURES")
                if i.get("ruleType") == "xperp" and i.get("instCategory") == "1" and i["state"] == "live" and i["settleCcy"] == "USD"}
        if len(live) < 40:
            raise ValueError("OKX nevrátila dost kontraktů")
        self.from_ = e.b_ms(archive.first) - 4 * b.DAY
        jobs = {}
        for s in archive.rates:
            plain = b.spot_base(s[:-4], spots) or s[:-4]
            i = live.get(plain)
            if i and self.wide.get(plain, 1e9) <= NARROW and not (s in self.at and self.open[:, self.at[s]][-40:].all()):
                jobs[s] = i, e.scale(s[:-4], plain), plain
        with cf.ThreadPoolExecutor(2) as ex:
            for s, got in zip(jobs, ex.map(lambda v: self.fetch(v[0]["instId"]), jobs.values())):
                i, f, plain = jobs[s]
                bars, rates = got
                size = float(i["ctVal"]) * float(i["ctMult"])
                self.okx[s] = coin({t: (m * f, c * f) for t, m, c in bars}, rates, size * float(i["lotSz"]) / f, self.wide[plain] / 1e4, int(i["listTime"]) + NEW)
        if jobs and sum(bool(x["bars"]) for x in self.okx.values()) < len(jobs) / 2:
            raise ValueError("OKX nevrátila ceny")

    def bind(self, bot):
        """Účet řekne, co drží. Držená mince zůstává na burze, kde byla otevřena, jinak by přechod nic nestál."""
        self.bot, self.file = bot, bot.data / "burzy.json"
        try:
            self.where = json.loads(self.file.read_text(encoding="utf-8")) if self.file.exists() else {}
        except ValueError:
            self.where = {}

    def fetch(self, name):
        """Hodinové svíčky [(čas, střed, závěr)] a sazby [(čas, sazba)] od začátku potřebného období."""
        bars, after = [], None
        while True:
            x = ask("market/history-candles", instId=name, bar="1H", limit=100, **({"after": after} if after else {}))
            bars += [(int(r[0]), sum(map(float, r[1:5])) / 4, float(r[4])) for r in x if float(r[5]) > 0]     # hodinu bez obchodu OKX posílá s poslední cenou
            if len(x) < 100 or int(x[-1][0]) <= self.from_:
                break
            after = x[-1][0]
        rates, after = [], None
        while True:
            x = ask("public/funding-rate-history", instId=name, limit=100, **({"after": after} if after else {}))
            rates += [(int(r["fundingTime"]), float(r.get("realizedRate") or r["fundingRate"])) for r in x]
            if len(x) < 100 or int(x[-1]["fundingTime"]) <= self.from_:
                break
            after = x[-1]["fundingTime"]
        return bars, sorted(rates)

    def close(self, s, at=None):
        """Závěr poslední hodiny s obchodem, která do času `at` skončila. Starší než tři dny se nepočítá."""
        hour, x = ((self.clock if at is None else at) // b.HOUR) * b.HOUR, self.okx[s]
        k = int(np.searchsorted(x["times"], hour)) - 1
        return x["bars"][int(x["times"][k])][1] if k >= 0 and x["times"][k] >= hour - QUIET else 0.0

    def there(self, s):
        """Je mince dnes na OKX? Rozhoduje se jednou denně a držená mince burzu nemění."""
        day = self.clock // b.DAY
        if self.seen.get(s, (None,))[0] != day:
            held = bool(self.bot and self.bot.s and s in self.bot.s["units"])
            now = self.where[s] == "OKX" and s in self.okx if held and s in self.where else self.rule(s)
            self.seen[s] = day, now
            if self.where.get(s) != ("OKX" if now else "Kraken"):
                self.where[s] = "OKX" if now else "Kraken"
                if self.file:
                    self.file.write_text(json.dumps(self.where, sort_keys=True), encoding="utf-8")
        return self.seen[s][1]

    def rule(self, s):
        """Přednost má Kraken, když tam mince měla aspoň polovinu z třiceti dní dost obratu."""
        if s not in self.okx or self.clock < self.okx[s]["since"]:
            return False
        d = (self.clock - self.t0) // b.DAY
        if s in self.at and self.open[max(d - 30, 0):d, self.at[s]].mean() >= .5:
            return False
        own, other = self.close(s), self.a.marks().get(s, 0)
        return own > 0 and other > 0 and abs(own / other - 1) <= OTHER

    def contracts(self):
        out = super().contracts()
        return out | {s: dict(out[s], step=x["lot"], minimum=x["lot"] * self.close(s)) for s, x in self.okx.items() if s in out and self.there(s)}

    def marks(self):
        return super().marks() | {s: v for s in self.okx if self.there(s) and (v := self.close(s)) > 0}

    def allow(self, symbols, day, rows=90):
        out = super().allow(symbols, day, rows)
        for j, s in enumerate(symbols):
            if s in self.okx and self.there(s):
                out[:, j] = True
        return out

    def half(self, s):
        return self.okx[s]["half"] if self.there(s) else super().half(s)

    def paid(self, s, start, end):
        if not self.there(s):
            return super().paid(s, start, end)
        return [(at, r, self.close(s, at)) for at, r in self.okx[s]["rates"] if start <= at <= end]

    def book(self, s):
        if not self.there(s):
            return super().book(s)
        hour, bars = self.clock // b.HOUR * b.HOUR, self.okx[s]["bars"]
        x, slip = bars.get(hour), self.okx[s]["half"]
        if not x:
            if self.close(s) > 0:
                raise OSError("v této hodině se na OKX neobchodovalo")      # bot to zkusí v dalším průchodu
            times = self.okx[s]["times"][self.okx[s]["times"] < hour]
            if not len(times):
                raise OSError("OKX nemá pro minci žádnou cenu")
            x, slip = (bars[int(times[-1])][1],) * 2, .02
        return [(x[0] * (1 - slip), 1e18)], [(x[0] * (1 + slip), 1e18)]
