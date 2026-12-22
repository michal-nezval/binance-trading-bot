"""Pokus 109: denní svíčky (UTC) stejných mincí na jiných burzách, jen veřejná data a jen do konce roku 2024.

    python burzy109.py coinbase|okx|upbit       jen mince, které na burze přežily dodnes
    python burzy109.py cbvse                   Coinbase i se zrušenými mincemi
    python burzy109.py zasoba|retezce|poplatky množství mincí a aktivita (Coin Metrics), stablecoiny a seznam protokolů (DefiLlama)
    python burzy109.py vyuziti|wiki            denní poplatky a obraty protokolů a řetězců (DefiLlama), návštěvy článků (Wikipedie)
"""
import json, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "data" / "lab95" / "m109"
FIRST, LAST = datetime(2020, 1, 1, tzinfo=timezone.utc), datetime(2025, 1, 1, tzinfo=timezone.utc)
OTHER = {"POL": "MATIC", "RENDER": "RNDR", "S": "FTM", "BEAMX": "BEAM", "LUNA2": "LUNA", "TOMO": "VIC", "RONIN": "RON", "NEIROETH": "NEIRO", "XEC": "BCHA", "LUNC": "LUNA", "LUNA": "WLUNA"}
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


def cbvse(coin):
    """Starší rozhraní Coinbase vydá i zrušené páry. Původní Luna tam byla jako WLUNA."""
    out, at = {}, FIRST
    while at < LAST:
        end = min(at + timedelta(days=300), LAST)
        rows = ask(f"https://api.exchange.coinbase.com/products/{coin}-USD/candles", start=at.isoformat(), end=(end - timedelta(days=1)).isoformat(), granularity=86400)
        if rows is None:
            return out
        for t, low, high, _, close, volume in rows:
            out[f"{datetime.fromtimestamp(t, timezone.utc):%Y-%m-%d}"] = (float(close), float(volume) * (high + low + close) / 3)
        at = end
        time.sleep(.45)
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


def pages(url, **query):
    out = []
    while url:
        x = ask(url, **query)
        out += x["data"]
        url, query = x.get("next_page_url"), {}
        time.sleep(.7)
    return out


def metrics(coins, names):
    """Coin Metrics community: {údaj: {mince: {den: hodnota}}}"""
    base, out = "https://community-api.coinmetrics.io/v4", {}
    for metric in names:
        have = {a["asset"] for a in pages(base + "/catalog-v2/asset-metrics", metrics=metric, page_size=10000) if any(f["frequency"] == "1d" for m in a["metrics"] for f in m["frequencies"])}
        want = [c for c in coins if c.lower() in have]
        out[metric] = {}
        for i in range(0, len(want), 40):
            for r in pages(base + "/timeseries/asset-metrics", assets=",".join(c.lower() for c in want[i:i + 40]), metrics=metric, frequency="1d", start_time="2020-06-01", end_time="2024-12-31", page_size=10000):
                if r.get(metric) is not None:
                    out[metric].setdefault(r["asset"].upper(), {})[r["time"][:10]] = float(r[metric])
        print(metric, len(out[metric]), "mincí", flush=True)
    return out


# Protokol se stejnou zkratkou, ale jiného projektu
WRONG = {"LIT", "ALPHA", "STX", "CHR", "MASK", "WIF", "XAI", "LUNA", "OMNI", "GAS", "ALT", "ZEN", "FLOW"}
WRONG_ONE = {("STRK", "strike"), ("BNB", "binance-alpha"), ("NEAR", "near-intents"), ("THE", "thena-perps")}


def uses(coins):
    """{poplatky|obraty: {mince: {den: USD}}}. Mince řetězce = součet aplikací na řetězci, jinak součet vlastních protokolů."""
    lists = json.loads((OUT / "poplatky.json").read_text())
    chains = {}
    for c in lists["chains"]:
        if c.get("tokenSymbol") and (c.get("tvl") or 0) > 0:
            chains.setdefault(c["tokenSymbol"].upper(), []).append((c["tvl"], c["name"]))
    chains = {k: max(v)[1] for k, v in chains.items()} | {"MATIC": "Polygon", "FTM": "Fantom", "LUNC": "Terra Classic"}
    chains.pop("LUNA", None), chains.pop("DYDX", None), chains.pop("RUNE", None)
    out, day = {"fees": {}, "dexs": {}}, lambda t: f"{datetime.fromtimestamp(int(t), timezone.utc):%Y-%m-%d}"
    for kind in out:
        slugs = {p["slug"] for p in lists[kind]}
        for c in coins:
            if c in chains and chains[c] in lists[kind + "-chains"]:
                urls = [f"https://api.llama.fi/overview/{kind}/" + requests.utils.quote(chains[c])]
            else:
                urls = [f"https://api.llama.fi/summary/{kind}/{p['slug']}" for p in lists["protocols"] if (p.get("symbol") or "").upper() == c and p["slug"] in slugs and c not in WRONG and (c, p["slug"]) not in WRONG_ONE]
            total = {}
            for u in urls[:8]:
                for t, v in (ask(u, excludeTotalDataChartBreakdown="true") or {}).get("totalDataChart") or []:
                    if v is not None and int(t) < LAST.timestamp():
                        total[day(t)] = total.get(day(t), 0) + float(v)
                time.sleep(.15)
            if total:
                out[kind][c] = total
        print(kind, len(out[kind]), "mincí", flush=True)
    return out


# Články o minci nebo o jejím řetězci na anglické Wikipedii
TITLES = {"BTC": "Bitcoin", "ETH": "Ethereum", "BNB": "BNB (cryptocurrency)", "DOGE": "Dogecoin", "XRP": "XRP Ledger", "ADA": "Cardano (blockchain platform)", "SOL": "Solana (blockchain platform)",
          "DOT": "Polkadot (blockchain platform)", "LINK": "Chainlink (blockchain oracle)", "LTC": "Litecoin", "BCH": "Bitcoin Cash", "ETC": "Ethereum Classic", "EOS": "EOS.IO", "XLM": "Stellar (payment network)",
          "TRX": "Tron (blockchain)", "XMR": "Monero", "ZEC": "Zcash", "DASH": "Dash (cryptocurrency)", "NEO": "Neo (cryptocurrency)", "XTZ": "Tezos", "ALGO": "Algorand", "AVAX": "Avalanche (blockchain platform)",
          "UNI": "Uniswap", "AAVE": "Aave", "MKR": "MakerDAO", "ATOM": "Cosmos (blockchain)", "FIL": "Filecoin", "MATIC": "Polygon (blockchain)", "SHIB": "Shiba Inu (cryptocurrency)", "AXS": "Axie Infinity",
          "SAND": "The Sandbox (video game)", "MANA": "Decentraland", "NEAR": "Near Protocol", "ICP": "Internet Computer", "LUNA": "Terra (blockchain)", "IOTA": "IOTA (technology)", "VET": "VeChain",
          "HBAR": "Hashgraph", "BAT": "Basic Attention Token", "PEPE": "Pepe (cryptocurrency)", "APE": "Bored Ape", "WLD": "World (blockchain)", "ENS": "Ethereum Name Service", "WAVES": "Waves (blockchain)",
          "OMG": "OMG Network", "ZIL": "Zilliqa", "QTUM": "Qtum", "SUSHI": "SushiSwap", "COMP": "Compound (finance)", "GRT": "The Graph (protocol)", "HNT": "Helium Network", "STORJ": "Storj", "ARB": "Arbitrum (blockchain)",
          "LDO": "Lido Finance", "CRV": "Curve Finance", "THETA": "Theta Network", "FTM": "Fantom (blockchain)", "APT": "Aptos (blockchain)", "SUI": "Sui (blockchain)", "TON": "TON (blockchain)", "KSM": "Kusama (blockchain)",
          "1INCH": "1inch", "DYDX": "DYdX", "FLOW": "Flow (blockchain)", "CELO": "Celo (blockchain)", "CHZ": "Chiliz", "ZEN": "Horizen", "DGB": "DigiByte", "RVN": "Ravencoin", "BONK": "Bonk (cryptocurrency)", "TAO": "Bittensor"}


def wiki(coins):
    """{mince: {den: návštěvy lidí}}. Sčítají se všechny názvy, které na článek vedou. Den před vznikem článku chybí."""
    from urllib.parse import quote
    head, out, missing = {"User-Agent": "research-script/1.0"}, {}, []

    def polite(url, **query):
        for wait in (2, 5, 15, 30, 60, 0):
            r = HTTP.get(url, params=query, headers=head, timeout=30)
            if r.status_code == 200:
                return r.json()
            if r.status_code == 404:
                return None
            time.sleep(float(r.headers.get("retry-after") or wait))
        raise OSError(f"Wikipedie odmítá: {r.status_code}")

    for c in coins:
        if c not in TITLES:
            continue
        x = polite("https://en.wikipedia.org/w/api.php", action="query", format="json", titles=TITLES[c], redirects=1, prop="redirects|revisions", rdlimit=50, rvlimit=1, rvdir="newer", rvprop="timestamp")
        page = next(iter(x["query"]["pages"].values()))
        if "revisions" not in page:
            missing.append(c)
            continue
        born, names, total = page["revisions"][0]["timestamp"][:10], {page["title"], TITLES[c]} | {r["title"] for r in page.get("redirects", [])}, {}
        for t in sorted(names)[:12]:
            y = polite("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/" + quote(t.replace(" ", "_"), safe="") + "/daily/20201001/20241231")
            for i in (y or {}).get("items", []):
                d = f"{i['timestamp'][:4]}-{i['timestamp'][4:6]}-{i['timestamp'][6:8]}"
                if d >= born:
                    total[d] = total.get(d, 0) + i["views"]
            time.sleep(.6)
        out[c] = total
        print(c, page["title"], born, len(total), flush=True)
    print("bez článku", missing)
    return out


def single(name, coins):
    if name == "vyuziti":
        return uses(coins)
    if name == "wiki":
        return wiki(coins)
    if name == "zasoba":
        return metrics(coins, ("CapMrktEstUSD", "AdrActCnt"))
    if name == "retezce":                                                               # stablecoiny na řetězci v USD
        out = {}
        for c in ask("https://stablecoins.llama.fi/stablecoinchains"):
            x = ask("https://stablecoins.llama.fi/stablecoincharts/" + requests.utils.quote(c["name"])) or []
            out[c["name"]] = {f"{datetime.fromtimestamp(int(r['date']), timezone.utc):%Y-%m-%d}": float(r["totalCirculating"].get("peggedUSD", 0)) for r in x if int(r["date"]) < LAST.timestamp()}
            time.sleep(.3)
        return out
    out = {}
    for kind in ("fees", "dexs"):                                                       # seznam protokolů i řetězců, historie jen těch, které patří k našim mincím
        x = ask(f"https://api.llama.fi/overview/{kind}", excludeTotalDataChart="true", excludeTotalDataChartBreakdown="true")
        out[kind] = [{k: p.get(k) for k in ("name", "displayName", "slug", "module", "category", "protocolType", "parentProtocol", "defillamaId", "chains", "totalAllTime")} for p in x["protocols"]]
        out[kind + "-chains"] = x["allChains"]
    out["protocols"] = [{k: p.get(k) for k in ("id", "name", "slug", "symbol", "parentProtocol", "category", "gecko_id", "chain")} for p in ask("https://api.llama.fi/protocols")]
    out["chains"] = ask("https://api.llama.fi/v2/chains")
    return out


def main(name):
    import csv
    OUT.mkdir(parents=True, exist_ok=True)
    coins = [r[0] for r in csv.reader(open(OUT / "mince.csv"))][1:]
    names = sorted(set(coins) | {OTHER[c] for c in coins if c in OTHER} | {"USDT"})
    f, done = OUT / f"{name}.json", {}
    if name not in ("coinbase", "cbvse", "okx", "upbit"):
        return f.write_text(json.dumps(single(name, names)))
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
