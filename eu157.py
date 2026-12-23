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
UNKNOWN, NARROW, NEW, OTHER = 30.0, 60.0, 3 * b.DAY, .1        # body: neznámé rozpětí a nejširší povolené; čekání po uvedení; rozdíl ceny proti Binance, od kterého jde o jinou minci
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


class Both(e.Kraken):
    def __init__(self, archive):
        super().__init__(archive)
        self.wide = json.loads((Path(__file__).resolve().parent / "okx-rozpeti.json").read_text(encoding="utf-8"))["body"]
        spots, self.okx = set(archive.spot), {}
        live = {i["instFamily"].split("-")[0]: i for i in ask("public/instruments", instType="FUTURES")
                if i.get("ruleType") == "xperp" and i.get("instCategory") == "1" and i["state"] == "live" and i["settleCcy"] == "USD"}
        self.from_ = e.b_ms(archive.first) - 4 * b.DAY
        jobs = {}
        for s in archive.rates:
            plain = b.spot_base(s[:-4], spots) or s[:-4]
            i = live.get(plain)
            if i and self.wide.get(plain, UNKNOWN) <= NARROW and not (s in self.at and self.open[:, self.at[s]][-40:].all()):
                jobs[s] = i, e.scale(s[:-4], plain), plain
        with cf.ThreadPoolExecutor(3) as ex:
            for s, got in zip(jobs, ex.map(lambda v: self.fetch(v[0]["instId"]), jobs.values())):
                i, f, plain = jobs[s]
                bars, rates = got
                size = float(i["ctVal"]) * float(i["ctMult"])
                self.okx[s] = dict(bars={t: (m * f, c * f) for t, m, c in bars}, rates=rates, lot=size * float(i["lotSz"]) / f, half=self.wide.get(plain, UNKNOWN) / 1e4, since=int(i["listTime"]) + NEW)

    def fetch(self, name):
        """Hodinové svíčky [(čas, střed, závěr)] a sazby [(čas, sazba)] od začátku potřebného období."""
        bars, after = [], None
        while True:
            x = ask("market/history-candles", instId=name, bar="1H", limit=100, **({"after": after} if after else {}))
            bars += [(int(r[0]), sum(map(float, r[1:5])) / 4, float(r[4])) for r in x]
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
        """Závěr poslední hodiny, která do času `at` skončila, nejvýš tři hodiny starý."""
        at = ((self.clock if at is None else at) // b.HOUR) * b.HOUR
        return next((v[1] for k in (1, 2, 3) if (v := self.okx[s]["bars"].get(at - k * b.HOUR))), 0.0)

    def there(self, s):
        """Obchoduje se teď mince na OKX? Přednost má Kraken, když tam měla aspoň polovinu z třiceti dní dost obratu."""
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
        return super().marks() | {s: self.close(s) for s in self.okx if self.there(s)}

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
        x = self.okx[s]["bars"].get(self.clock // b.HOUR * b.HOUR)
        if not x:
            raise OSError("v této hodině se na OKX neobchodovalo")
        return [(x[0] * (1 - self.okx[s]["half"]), 1e18)], [(x[0] * (1 + self.okx[s]["half"]), 1e18)]
