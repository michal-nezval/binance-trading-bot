"""Only public, unauthenticated Binance Spot market data. All timestamps are UTC ms."""
import json
import math
import sqlite3
import time
from dataclasses import astuple, dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

HOUR = 3_600_000
STEP = HOUR // 4
SYMBOL = "BTCUSDT"
API = "https://data-api.binance.vision/api/v3/"


def stamp(day):
    return int(datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() * 1000)


def utc(t):
    return datetime.fromtimestamp(t / 1000, timezone.utc).strftime("%Y-%m-%d %H:%M")


@dataclass(frozen=True)
class Bar:
    t: int
    open: float
    high: float
    low: float
    close: float

    def __post_init__(self):
        if (self.t % STEP or not all(math.isfinite(x) for x in
                                    (self.open, self.high, self.low, self.close))
                or not 0 < self.low <= min(self.open, self.close)
                or self.high < max(self.open, self.close)):
            raise ValueError(f"Neplatná svíčka {self.t}")


class RateLimit(Exception):
    def __init__(self, seconds):
        self.seconds = seconds
        super().__init__(f"Binance omezila požadavky, pauza {seconds} s.")


def get(endpoint, **params):
    if endpoint not in ("klines", "time", "depth"):
        raise ValueError("Povolena jsou pouze tržní data.")
    url = API + endpoint + ("?" + urlencode(params) if params else "")
    for attempt in range(3):
        try:
            with urlopen(url, timeout=20) as response:
                return json.load(response)
        except HTTPError as exc:
            if exc.code in (418, 429):
                raise RateLimit(max(60, int(exc.headers.get("Retry-After", 300)))) from exc
            if exc.code < 500 or attempt == 2:
                raise
        except (URLError, TimeoutError, ConnectionError):
            if attempt == 2:
                raise
        time.sleep(2 ** attempt)


def parse(rows, start):
    if not isinstance(rows, list):
        raise ValueError("Chybná odpověď Binance.")
    bars = []
    for row in rows:
        if not isinstance(row, list) or len(row) < 7 or any(x is None for x in row[:7]):
            raise ValueError("Chybí hodnoty svíčky Binance.")
        bar = Bar(int(row[0]), *map(float, row[1:5]))
        if bar.t != start or int(row[6]) != start + STEP - 1:
            raise ValueError(f"Nesouvislá data Binance od {utc(start)} UTC.")
        bars.append(bar)
        start += STEP
    if not bars:
        raise ValueError(f"Chybí data Binance od {utc(start)} UTC.")
    return bars


def connect(path=Path("data/btcusdt-15m.sqlite3")):
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=30)
    db.execute("CREATE TABLE IF NOT EXISTS bars(t INTEGER PRIMARY KEY, o REAL, h REAL, l REAL, c REAL)")
    db.execute("CREATE TABLE IF NOT EXISTS paper(id INTEGER PRIMARY KEY, start INTEGER, version TEXT)")
    db.execute("CREATE TABLE IF NOT EXISTS worker(id INTEGER PRIMARY KEY, token TEXT)")
    return db


def history(db, start, end, offline=False):
    """Return a gap-free closed range [start, end). Fill only missing stretches."""
    cached = {r[0]: Bar(*r) for r in db.execute(
        "SELECT * FROM bars WHERE t>=? AND t<? ORDER BY t", (start, end))}
    result = []
    t = start
    while t < end:
        if t in cached:
            result.append(cached[t])
            t += STEP
            continue
        if offline:
            raise ValueError(f"V místní historii chybí {utc(t)} UTC.")
        stop = t + STEP
        while stop < min(end, t + 1000 * STEP) and stop not in cached:
            stop += STEP
        page = parse(get("klines", symbol=SYMBOL, interval="15m", startTime=t,
                         endTime=stop - 1, limit=(stop - t) // STEP), t)
        if page[-1].t >= stop:
            raise ValueError("Neočekávaný rozsah dat.")
        with db:
            db.executemany("INSERT OR IGNORE INTO bars VALUES (?,?,?,?,?)", map(astuple, page))
        result.extend(page)
        t = page[-1].t + STEP
    return result


def current_time():
    data = get("time")
    if not isinstance(data, dict) or not isinstance(data.get("serverTime"), int):
        raise ValueError("Chybí čas Binance.")
    now = data["serverTime"]
    if abs(now - time.time() * 1000) > 120_000:
        raise ValueError("Čas počítače a Binance se liší o více než dvě minuty.")
    return now


def ticker(boundary):
    return parse(get("klines", symbol=SYMBOL, interval="15m", limit=1), boundary)[0]


