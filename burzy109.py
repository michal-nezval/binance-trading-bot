"""Pokus 109: denní svíčky (UTC) stejných mincí na jiných burzách, jen veřejná data a jen do konce roku 2024.

    python burzy109.py coinbase|okx|upbit
"""
import json, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "data" / "lab95" / "m109"
FIRST, LAST = datetime(2020, 1, 1, tzinfo=timezone.utc), datetime(2025, 1, 1, tzinfo=timezone.utc)
OTHER = {"POL": "MATIC", "RENDER": "RNDR", "S": "FTM", "BEAMX": "BEAM", "LUNA2": "LUNA", "TOMO": "VIC", "RONIN": "RON", "NEIROETH": "NEIRO", "XEC": "BCHA", "LUNC": "LUNA"}
HTTP = requests.Session()


def ask(url, **query):
    for wait in (1, 2, 4, 8, 16, 0):
        try:
            r = HTTP.get(url, params=query, timeout=20, headers={"User-Agent": "research"})
            if r.status_code in (400, 404):
                return None
            if r.status_code == 200:
                return r.json()
        except requests.RequestException:
            pass
        time.sleep(wait)
    raise OSError(f"{url} neodpovídá")


def coinbase(coin):
    """Den: (závěrečná cena v USD, obrat v USD)"""
    out, at = {}, FIRST
    while at < LAST:
        end = min(at + timedelta(days=300), LAST)
        x = ask(f"https://api.coinbase.com/api/v3/brokerage/market/products/{coin}-USD/candles", start=int(at.timestamp()), end=int(end.timestamp()) - 1, granularity="ONE_DAY")
        if x is None:
            return out
        for c in x.get("candles", []):
            out[f"{datetime.fromtimestamp(int(c['start']), timezone.utc):%Y-%m-%d}"] = (float(c["close"]), float(c["volume"]) * (float(c["high"]) + float(c["low"]) + float(c["close"])) / 3)
        at = end
        time.sleep(.3)
    return out


def okx(coin):
    out, after = {}, int(LAST.timestamp() * 1000)
    while True:
        x = ask("https://www.okx.com/api/v5/market/history-candles", instId=f"{coin}-USDT", bar="1Dutc", after=after, limit=100)
        rows = (x or {}).get("data") or []
        for c in rows:
            if int(c[0]) >= FIRST.timestamp() * 1000:
                out[f"{datetime.fromtimestamp(int(c[0]) / 1000, timezone.utc):%Y-%m-%d}"] = (float(c[4]), float(c[7]))
        if len(rows) < 100 or int(rows[-1][0]) < FIRST.timestamp() * 1000:
            return out
        after = int(rows[-1][0])
        time.sleep(.45)


def upbit(coin):
    """Obrat i cena ve wonech, dny podle UTC."""
    out, to = {}, LAST
    while to > FIRST:
        rows = ask("https://api.upbit.com/v1/candles/days", market=f"KRW-{coin}", count=200, to=f"{to:%Y-%m-%dT%H:%M:%SZ}") or []
        for c in rows:
            out[c["candle_date_time_utc"][:10]] = (float(c["trade_price"]), float(c["candle_acc_trade_price"]))
        if len(rows) < 200:
            return out
        to = datetime.fromisoformat(rows[-1]["candle_date_time_utc"]).replace(tzinfo=timezone.utc)
        time.sleep(.45)
    return out


def main(name):
    import csv
    OUT.mkdir(parents=True, exist_ok=True)
    coins = [r[0] for r in csv.reader(open(OUT / "mince.csv"))][1:]
    names = sorted(set(coins) | {OTHER[c] for c in coins if c in OTHER} | {"USDT"})
    f, done = OUT / f"{name}.json", {}
    if f.exists():
        done = json.loads(f.read_text())
    todo = [c for c in names if c not in done]
    with ThreadPoolExecutor(4) as pool:
        for k, (c, x) in enumerate(zip(todo, pool.map(globals()[name], todo))):
            done[c] = x
            if k % 20 == 19:
                f.write_text(json.dumps(done))
    f.write_text(json.dumps(done))
    have = [c for c in coins if done.get(c) or done.get(OTHER.get(c))]
    print(name, "mincí", len(have), "z", len(coins), "dní", sum(len(x) for x in done.values()))


if __name__ == "__main__":
    main(sys.argv[1])
