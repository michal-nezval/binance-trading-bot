"""Virtuální účet 167: rozdíl financování mezi pěti evropskými burzami. Pravidla v PLAN167.md. Jen veřejná data bez klíče, žádné pokyny.

    python rozdil167.py --box ucet94/167

U každé mince je dlouhá pozice na burze s nejnižší sazbou a krátká na burze s nejvyšší. Každé spuštění doplní dny, které už skončily.
Rozhoduje se první den a potom každé pondělí v 0:00 UTC. Držená mince své dvě burzy nemění.
"""
import argparse, io, json, re, time, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import pandas as pd
import requests
from rozdil160 import CAPITAL, COUNT, ENTER, HTTP, KRAKEN, OKX, RANK, SHARE, STAY, WINDOW, ask, kraken_days, okx_days, span, stamp, table

GEMINI, BITSTAMP, ONE = "https://api.gemini.com/", "https://www.bitstamp.net/api/v2/", "https://api.onetrading.com/fast/v1/"
FEES = dict(kraken=.0005, okx=.0005, bitstamp=.0005, onetrading=.0020, gemini=.0010)    # okamžitý pokyn; Bitstamp a Gemini jsou odhad směrem nahoru
NAMES = dict(kraken="Kraken", okx="OKX", bitstamp="Bitstamp", onetrading="One Trading", gemini="Gemini")
TURNOVER, NARROW, GONE = 1e5, .001, .02         # medián obratu za 30 dní, nejširší poloviční rozpětí, srážka při zmizení kontraktu
DAY = pd.Timedelta(days=1)


def half(bid, ask_):
    bid, ask_ = float(bid or 0), float(ask_ or 0)
    return (ask_ - bid) / (ask_ + bid) if 0 < bid <= ask_ else np.nan


def kraken_list():
    k = {i["symbol"]: i for i in ask(KRAKEN + "derivatives/api/v3/tickers")["tickers"]}
    name = lambda s: {"XBT": "BTC", "XDG": "DOGE"}.get(s[3:-3], s[3:-3])
    return {name(s): (s, half(k[s].get("bid"), k[s].get("ask")), float(k[s].get("volumeQuote") or 0)) for i in ask(KRAKEN + "derivatives/api/v3/instruments")["instruments"]
            if i["tradeable"] and (s := i["symbol"]).startswith("PF_") and s.endswith("USD") and s in k}


def okx_list():
    o = {i["instId"]: i for i in ask(OKX + "market/tickers", instType="FUTURES")["data"]}
    return {i["instFamily"].split("-")[0]: (s, half(o[s]["bidPx"], o[s]["askPx"]), float(o[s]["volCcy24h"] or 0) * float(o[s]["last"] or 0)) for i in ask(OKX + "public/instruments", instType="FUTURES")["data"]
            if i.get("ruleType") == "xperp" and i.get("instCategory") == "1" and i["state"] == "live" and i["settleCcy"] == "USD" and (s := i["instId"]) in o}


def bitstamp_list():
    out = {}
    for i in ask(BITSTAMP + "markets/"):
        if i.get("market_type") == "PERPETUAL" and i.get("asset_class") == "CRYPTO" and i.get("trading") == "Enabled":
            t = ask(f"{BITSTAMP}ticker/{i['market_symbol']}/")
            out[i["base_currency"]] = i["market_symbol"], half(t.get("bid"), t.get("ask")), np.inf
    return out


def one_list():
    t = {i["instrument_code"]: i for i in ask(ONE + "market-ticker")}
    return {i["base"]["code"]: (s, half(t[s].get("highest_bid"), t[s].get("lowest_ask")), np.inf) for i in ask(ONE + "instruments")
            if i["type"] != "SPOT" and i["state"] == "ACTIVE" and i["quote"]["code"] == "USD" and (s := i["id"]) in t}


def gemini_list():
    out = {}
    for i in ask(GEMINI + "v1/symbols/details/all"):
        if i.get("product_type") == "swap" and i["status"] == "open" and i["quote_currency"] == "USDC":
            q = ask(f"{GEMINI}v1/book/{i['symbol'].lower()}", limit_bids=1, limit_asks=1)
            out[i["base_currency"]] = i["symbol"], half(*((q.get(k) or [{}])[0].get("price") for k in ("bids", "asks"))), np.inf
    return out


def bitstamp_days(symbol, first):
    days, rates, until = span(first), {}, int(time.time())
    while True:
        x = ask(f"{BITSTAMP}funding_rate_history/{symbol}/", limit=100, until_timestamp=until)["funding_rate_history"]
        rates |= {pd.Timestamp(int(r["timestamp"]), unit="s").round("min"): float(r["funding_rate"]) for r in x}
        oldest = min((int(r["timestamp"]) for r in x), default=0)
        if len(x) < 100 or oldest < days[0].timestamp() or oldest >= until:
            break
        until = oldest - 1
    live = next((t for t in sorted(rates) if rates[t]), None)           # samé nuly před začátkem obchodování nejsou sazba
    c = ask(f"{BITSTAMP}ohlc/{symbol}/", step=86400, limit=1000, start=int(days[0].timestamp()) - 86400, exclude_current_candle="true")["data"]["ohlc"]
    return table({t: r for t, r in rates.items() if live is not None and t >= live}, [(pd.Timestamp(int(i["timestamp"]), unit="s"), float(i["close"]), float(i["close"]) * float(i["volume"])) for i in c], days)


def one_days(symbol, first):
    days, now = span(first), pd.Timestamp.now("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")
    start, rates, cursor = (days[0] - DAY).strftime("%Y-%m-%dT00:00:00Z"), {}, None
    while True:
        x = ask(ONE + "funding-rate/history", instrument_code=symbol, limit=100, **{"from": start, "to": now}, **({"cursor": cursor} if cursor else {}))
        rates |= {stamp(r["time"]): float(r["funding_rate"]) for r in x["funding_rates"]}
        cursor = x.get("cursor")
        if not cursor or len(x["funding_rates"]) < 100:
            break
    c = ask(f"{ONE}candlesticks/{symbol}", unit="DAYS", period=1, **{"from": start, "to": now})["candlesticks"]
    return table(rates, [(pd.Timestamp(i["start_time"]).tz_localize(None), float(i["close"]), float(i["volume"])) for i in c if pd.Timestamp(i["start_time"]).tz_localize(None) >= days[0] - DAY], days)


def report_rows(data):
    """Přehled plateb Gemini je sešit Excelu: [(čas, částka za jednu minci v USD)]. Kladnou částku platí dlouhá pozice."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        xml = z.read("xl/worksheets/sheet1.xml").decode("utf-8")
    out = {}
    for row in re.findall(r"<row[^>]*>(.*?)</row>", xml, re.S)[1:]:
        c = {k: re.sub(r"<[^>]+>", "", v).strip() for k, v in re.findall(r'<c r="([A-Z]+)\d+"[^>]*>(.*?)</c>', row, re.S)}
        if c.get("D", "").lower() in ("true", "1") and c.get("B") and c.get("C"):
            t = (pd.Timestamp("1899-12-30") + pd.Timedelta(days=float(c["B"]))).round("min")
            out[t] = float(c["C"]) or out.get(t, 0.0)
    return out


def gemini_days(symbol, first):
    days = span(first)
    c = ask(f"{GEMINI}v2/candles/{symbol.lower()}/1day")
    bars = [(stamp(i[0]), float(i[4]), float(i[4]) * float(i[5])) for i in c]
    for wait in (2, 6, 15, None):
        r = HTTP.get(GEMINI + "v1/fundingamountreport/records.xlsx", timeout=60, headers={"User-Agent": "paper-bot"},
                     params=dict(symbol=symbol, fromDate=str((days[0] - DAY).date()), toDate=str((days[-1] + 2 * DAY).date()), numRows=5000))
        if r.status_code == 200:
            break
        if wait is None:
            raise OSError("Gemini nevrátila přehled plateb")
        time.sleep(wait)
    out = table(report_rows(r.content), bars, days)
    return out.assign(rate=out.rate / out.price)                        # částka za minci dělená cenou na začátku dne


VENUES = dict(kraken=(kraken_list, kraken_days), okx=(okx_list, okx_days), bitstamp=(bitstamp_list, bitstamp_days), onetrading=(one_list, one_days), gemini=(gemini_list, gemini_days))


def offers(tables, spread, day):
    """{mince: {burza: roční sazba}} pro kontrakty, které jdou v den `day` obchodovat."""
    out = {}
    for (v, c), t in tables.items():
        past = t.rate[(t.index < day) & (t.index >= day - WINDOW * DAY)].dropna()
        if len(past) >= 10 and spread.get((v, c), 1) <= NARROW and np.isfinite(t.price.reindex([day, day + DAY])).all() and t.usd[t.index <= day].tail(30).median() >= TURNOVER:
            out.setdefault(c, {})[v] = float(past.mean() * 365)
    return out


def choose(held, rates):
    """Nová sestava {mince: [dlouhá burza, krátká burza]}. Držená mince zůstává, dokud je mezi deseti nejlepšími a její vlastní dvojice má rozdíl nad 2 %."""
    best = {c: (min(r, key=r.get), max(r, key=r.get)) for c, r in rates.items() if len(r) >= 2}
    gap = {c: rates[c][b] - rates[c][a] for c, (a, b) in best.items()}
    order = sorted(gap, key=lambda c: -gap[c])
    keep = {c: list(p) for c, p in held.items() if c in order[:RANK] and all(v in rates[c] for v in p) and rates[c][p[1]] - rates[c][p[0]] > STAY}
    for c in order:
        if len(keep) < COUNT and c not in keep and gap[c] > ENTER:
            keep[c] = list(best[c])
    return keep


def advance(s, tables, spread, today):
    """Doplní do stavu všechny ukončené dny. tables = {(burza, mince): denní tabulka}, spread = {(burza, mince): poloviční rozpětí}."""
    cost = lambda c, pair: sum(FEES[v] + min(np.nan_to_num(spread.get((v, c), GONE), nan=GONE), GONE) for v in pair)
    day = pd.Timestamp(s["day"]) + DAY if s["day"] else pd.Timestamp(s["start"])
    while day + DAY <= today:
        spent = 0.0
        lost = [c for c, p in s["held"].items() if any((v, c) not in tables for v in p)]            # burza kontrakt zrušila
        if day.dayofweek == 0 or not s["day"] or lost:
            old = {c: p for c, p in s["held"].items() if c not in lost}
            new = choose(old, offers(tables, spread, day)) if day.dayofweek == 0 or not s["day"] else old
            moves = [(c, p) for c, p in s["held"].items() if new.get(c) != p] + [(c, p) for c, p in new.items() if s["held"].get(c) != p]
            spent = sum(SHARE * cost(c, p) for c, p in moves)
            s["trades"] += 2 * len(moves)
            s["held"] = new
        fund = price = 0.0
        for c, (a, b) in s["held"].items():
            x, y = tables[a, c].reindex([day, day + DAY]), tables[b, c].reindex([day, day + DAY])
            fund += SHARE * (np.nan_to_num(y.rate.iloc[0]) - np.nan_to_num(x.rate.iloc[0]))
            if np.isfinite([*x.price, *y.price]).all():
                price += SHARE * (x.price.iloc[1] / x.price.iloc[0] - y.price.iloc[1] / y.price.iloc[0])
        e = s["equity"]
        s["equity"] = e * (1 + fund + price - spent)
        for k, v in (("funding", fund), ("basis", price), ("costs", spent)):
            s[k] += e * v
        s["rows"].append([str(day.date()), round(s["equity"], 4), round(e * fund, 5), round(e * price, 5), round(e * spent, 5), " ".join(f"{c}:{a}>{b}" for c, (a, b) in s["held"].items())])
        s["day"], day = str(day.date()), day + DAY
    s["gap"] = {}
    for c, (a, b) in s["held"].items():                                 # poslední známý rozdíl sazeb, jen do výpisu
        r = [tables[v, c].rate[tables[v, c].index < day].tail(WINDOW).mean() * 365 for v in (a, b)]
        s["gap"][c] = round(float(np.nan_to_num(r[1] - r[0])), 4)
    return s


def report(s):
    n = lambda v, k=2: f"{v:,.{k}f}".replace(",", "\u00a0").replace(".", ",").replace("-", "−")
    path = np.array([CAPITAL] + [r[1] for r in s["rows"]])
    out = ["# Virtuální účet 167: rozdíl financování mezi pěti burzami", "", f"Stav po dni {s['day']}. Běží od {s['start']}. Žádné skutečné pokyny ani klíče. Pravidla jsou v PLAN167.md.", "",
           "| | |", "|---|---:|", f"| Hodnota účtu | {n(s['equity'])} USD |", f"| Výsledek od začátku | {n((s['equity'] / CAPITAL - 1) * 100)} % |", f"| Největší propad | {n((1 - path / np.maximum.accumulate(path)).max() * 100)} % |",
           f"| Inkasované financování | {n(s['funding'])} USD |", f"| Kolísání rozdílu cen mezi burzami | {n(s['basis'])} USD |", f"| Náklady | {n(-s['costs'])} USD |", f"| Výměn pozic | {s['trades']} |", "",
           "## Držené páry", "", "Pětina účtu na každé straně. Rozdíl sazeb je za posledních 14 dní, přepočtený na rok.", "", "| Mince | Koupeno na | Prodáno nakrátko na | Rozdíl sazeb |", "|---|---|---|---:|"]
    out += [f"| {c} | {NAMES[a]} | {NAMES[b]} | {n(s['gap'].get(c, 0) * 100, 1)} % |" for c, (a, b) in s["held"].items()]
    out += ["", "## Poslední dny", "", "| Den | Hodnota | Financování | Rozdíl cen | Náklady |", "|---|---:|---:|---:|---:|"] + [f"| {d} | {n(e)} | {n(f, 3)} | {n(p, 3)} | {n(-c or 0.0, 3)} |" for d, e, f, p, c, _ in s["rows"][-14:]]
    return "\n".join(out) + "\n"


def collect(held, first):
    """Seznamy a denní tabulky všech burz. Nedostupná burza se vynechá, pokud na ní účet nic nedrží."""
    lists = {}
    for v, (listing, _) in VENUES.items():
        try:
            lists[v] = listing()
            if not lists[v]:
                raise OSError("prázdný seznam kontraktů")
        except (OSError, ValueError, KeyError, TypeError, requests.RequestException) as e:
            if any(v in p for p in held.values()):
                raise
            print("POZOR burza", v, "vynechána:", type(e).__name__, e)
    spread = {(v, c): x[1] for v, l in lists.items() for c, x in l.items()}
    fine = lambda v, c: c in held and v in held[c] or lists[v][c][2] >= TURNOVER / 3 and spread[v, c] <= NARROW * 1.5
    crypto = {c for v in ("okx", "bitstamp", "gemini") for c in lists.get(v, ())}       # Kraken a One Trading mají v seznamu i akcie, tyhle tři ne
    coins = {c for l in lists.values() for c in l if c in crypto or c in held}
    want = [(v, c) for c in sorted(coins) for v in lists if c in lists[v] and fine(v, c)]
    many = {c for c in coins if sum(k == c for _, k in want) >= 2}
    want = [(v, c) for v, c in want if c in many or c in held]
    with ThreadPoolExecutor(3) as ex:
        return dict(zip(want, ex.map(lambda k: VENUES[k[0]][1](lists[k[0]][k[1]][0], first), want))), spread


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--box", required=True)
    a.add_argument("--begin", default="2026-12-24", help="první den nového účtu")
    a = a.parse_args()
    box, today = Path(a.box), pd.Timestamp.now("UTC").tz_localize(None).normalize()
    box.mkdir(parents=True, exist_ok=True)
    file = box / "state.json"
    s = json.loads(file.read_text(encoding="utf-8")) if file.exists() else dict(start=a.begin, day=None, equity=CAPITAL, held={}, gap={}, funding=0.0, basis=0.0, costs=0.0, trades=0, rows=[])
    todo = pd.Timestamp(s["day"]) + DAY if s["day"] else pd.Timestamp(s["start"])
    if todo + DAY > today:
        print("167: žádný nový ukončený den")
        return
    tables, spread = collect(s["held"], (todo - pd.Timedelta(days=45)).normalize())
    s = advance(s, tables, spread, today)
    tmp = file.with_suffix(".tmp")
    tmp.write_text(json.dumps(s, indent=1), encoding="utf-8")
    tmp.replace(file)
    pd.DataFrame(s["rows"], columns=["den", "hodnota", "financovani", "rozdil_cen", "naklady", "pary"]).to_csv(box / "equity.csv", index=False)
    (box / "stav.md").write_text(report(s), encoding="utf-8")
    print("167 do", s["day"], "| účet", round(s["equity"], 3), "| páry", " ".join(f"{c}:{a}>{b}" for c, (a, b) in s["held"].items()), "| financování", round(s["funding"], 3))


if __name__ == "__main__":
    main()
