"""Nahrává živé kotace perpetualů Krakenu a spotu Binance. Jen veřejná data bez klíče.

    python nahravac104.py [vteřin mezi snímky]

Každý snímek má nabídku, poptávku a indexovou cenu všech kryptoměnových perpetualů Krakenu a nejlepší ceny téže mince na spotu Binance.
"""
import concurrent.futures as cf, json, sys, time
from pathlib import Path
import numpy as np
import requests

OUT = Path(__file__).resolve().parent / "data" / "kraken" / "live"
KRAKEN, BINANCE = "https://futures.kraken.com/derivatives/api/v3/", "https://data-api.binance.vision/api/v3/ticker/bookTicker"
ALIAS = {"XBT": "BTC", "XDG": "DOGE"}
CHUNK = 300


def pairs(k, b):
    """Kontrakty Krakenu s protějškem na spotu Binance."""
    kinds = {i["symbol"]: i.get("category") for i in k.get(KRAKEN + "instruments", timeout=20).json()["instruments"]}
    spot = {i["symbol"] for i in b.get(BINANCE, timeout=20).json() if float(i["bidPrice"]) > 0}
    out = {}
    for s, kind in kinds.items():
        if s.startswith("PF_") and s.endswith("USD") and kind not in ("xStocks", "Equities", "Commodities", "Forex", "Pre-IPO", "Indices", "Stablecoin"):
            base = s[3:-3]
            base = ALIAS.get(base, base)
            if base + "USDT" in spot:
                out[s] = base + "USDT"
    return out


def main():
    every = float(sys.argv[1]) if len(sys.argv) > 1 else 3.0
    OUT.mkdir(parents=True, exist_ok=True)
    k, b = requests.Session(), requests.Session()
    both = pairs(k, b)
    names, spot = list(both), list(both.values())
    at = {s: i for i, s in enumerate(names)}
    place = {s: i for i, s in enumerate(spot)}
    print("mincí", len(names), flush=True)
    rows, times = [], []
    with cf.ThreadPoolExecutor(2) as ex:
        while True:
            t0 = time.time()
            try:
                a, c = ex.submit(lambda: (k.get(KRAKEN + "tickers", timeout=10).json(), time.time())), ex.submit(lambda: (b.get(BINANCE, timeout=10).json(), time.time()))
                (x, tx), (y, ty) = a.result(), c.result()
                row = np.full((len(names), 9), np.nan, np.float64)
                for i in x["tickers"]:
                    if i["symbol"] in at and i.get("bid") and i.get("ask"):
                        row[at[i["symbol"]], :7] = i["bid"], i["ask"], i.get("bidSize") or 0, i.get("askSize") or 0, i.get("indexPrice") or np.nan, i.get("last") or np.nan, i.get("volumeQuote") or 0
                for i in y:
                    if i["symbol"] in place:
                        row[place[i["symbol"]], 7:] = float(i["bidPrice"]), float(i["askPrice"])
                rows.append(row)
                times.append((t0, tx, ty))
            except (requests.RequestException, ValueError, KeyError) as e:
                print(time.strftime("%H:%M:%S"), type(e).__name__, flush=True)
                time.sleep(5)
            if len(rows) >= CHUNK:
                np.savez_compressed(OUT / f"{int(times[0][0])}.npz", x=np.array(rows), t=np.array(times), names=np.array(names), spot=np.array(spot))
                print(time.strftime("%H:%M:%S"), "uloženo", len(rows), flush=True)
                rows, times = [], []
            time.sleep(max(0, every - (time.time() - t0)))


if __name__ == "__main__":
    main()
