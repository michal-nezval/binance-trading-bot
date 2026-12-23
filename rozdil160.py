"""Virtuální účet 160: rozdíl financování mezi OKX X-Perps a Krakenem. Pravidla v PLAN160.md. Jen veřejná data bez klíče, žádné pokyny.

    python rozdil160.py --box ucet94/160

Stejnou minci drží dlouze na Krakenu a krátce na OKX, pohyb ceny se vyruší a zůstane rozdíl sazeb. Každé spuštění doplní dny, které už skončily.
Rozhoduje se první den a potom každé pondělí v 0:00 UTC. Ceny jsou denní závěry obou burz, náklady poplatek a poloviční rozpětí změřené při spuštění.
"""
import argparse, json, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import pandas as pd
import requests
from kraken102 import RENAMED

KRAKEN, OKX = "https://futures.kraken.com/", "https://eea.okx.com/api/v5/"
CAPITAL, COUNT, SHARE, FEE = 100.0, 5, .2, .0005        # USD, nejvýš párů, podíl kapitálu na pár a poplatek za stranu
ENTER, STAY, RANK = .05, .02, 10                        # roční rozdíl pro vstup a setrvání a nejhorší pořadí pro setrvání
TURNOVER, NARROW, WINDOW = 1e6, .001, 14                # obrat na Krakenu, nejširší rozpětí na OKX a dny průměru sazeb
HTTP = requests.Session()


def ask(url, **query):
    for wait in (1, 3, 8, None):
        try:
            r = HTTP.get(url, params=query, timeout=60, headers={"User-Agent": "paper-bot"})
            if r.status_code == 200:
                x = r.json()
                if not isinstance(x, dict) or x.get("code", "0") == "0":        # kód vrací jen OKX
                    return x
        except (requests.RequestException, ValueError):
            pass
        if wait:
            time.sleep(wait)
    raise OSError(f"burza neodpovídá: {url}")


def pairs():
    """{mince: (kontrakt Krakenu, kontrakt OKX, rozpětí Kraken, rozpětí OKX, obrat Krakenu za 24 h)}"""
    listed = {i["symbol"] for i in ask(KRAKEN + "derivatives/api/v3/instruments")["instruments"] if i["tradeable"]}
    k = {i["symbol"]: i for i in ask(KRAKEN + "derivatives/api/v3/tickers")["tickers"]}
    o = {i["instId"]: i for i in ask(OKX + "market/tickers", instType="FUTURES")["data"]}
    half = lambda bid, ask_: (float(ask_) - float(bid)) / (float(ask_) + float(bid)) if bid and ask_ and 0 < float(bid) <= float(ask_) else np.nan
    out = {}
    for i in ask(OKX + "public/instruments", instType="FUTURES")["data"]:
        if i.get("ruleType") == "xperp" and i.get("instCategory") == "1" and i["state"] == "live" and i["settleCcy"] == "USD":
            base = i["instFamily"].split("-")[0]
            for alias in RENAMED.get(base, (base,)):
                s = f"PF_{alias}USD"
                if s in listed and s in k and i["instId"] in o:
                    out[base] = s, i["instId"], half(k[s].get("bid"), k[s].get("ask")), half(o[i["instId"]]["bidPx"], o[i["instId"]]["askPx"]), float(k[s].get("volumeQuote") or 0)
                    break
    return out


def stamp(ms):
    return pd.Timestamp(int(ms), unit="ms")


def daily(rates, days):
    """Součet plateb po dnech. Platby v (D, D+1] patří dni D."""
    s = pd.Series(dict(rates), dtype=float)
    return s.groupby((s.index - pd.Timedelta(seconds=1)).floor("D")).sum().reindex(days) if len(s) else pd.Series(np.nan, days)


def table(rates, bars, days):
    """Denní tabulka jedné burzy: sazba dne, cena na začátku dne a obrat předchozího dne. bars = [(začátek dne, závěr, obrat USD)]."""
    x = pd.DataFrame(bars, columns=["t", "price", "usd"], dtype=object).set_index("t").astype(float)
    x.index = pd.DatetimeIndex(x.index) + pd.Timedelta(days=1)          # závěr svíčky dne D−1 je cena v D 0:00
    return x[~x.index.duplicated()].reindex(days).assign(rate=daily(rates, days))


def span(first):
    return pd.date_range(first, pd.Timestamp.now("UTC").tz_localize(None).normalize())


def kraken_days(symbol, first):
    days = span(first)
    rates = [(pd.Timestamp(r["timestamp"]).tz_localize(None), r["relativeFundingRate"]) for r in ask(KRAKEN + "derivatives/api/v3/historical-funding-rates", symbol=symbol)["rates"] if r["timestamp"][:10] >= str(first)[:10]]
    c = ask(f"{KRAKEN}api/charts/v1/trade/{symbol}/1d", **{"from": int(pd.Timestamp(first).timestamp()) - 86400, "to": int(time.time())})["candles"]
    return table(rates, [(stamp(i["time"]), float(i["close"]), float(i["close"]) * float(i["volume"])) for i in c], days)


def okx_days(symbol, first):
    days, rates, bars, after = span(first), [], [], None
    while True:
        x = ask(OKX + "public/funding-rate-history", instId=symbol, limit=100, **({"after": after} if after else {}))["data"]
        rates += [(stamp(r["fundingTime"]), float(r.get("realizedRate") or r["fundingRate"])) for r in x]
        if len(x) < 100 or stamp(x[-1]["fundingTime"]) < days[0]:
            break
        after = x[-1]["fundingTime"]
    after = None
    while True:
        x = ask(OKX + "market/history-candles", instId=symbol, bar="1Dutc", limit=100, **({"after": after} if after else {}))["data"]
        bars += [(stamp(r[0]), float(r[4]), float(r[7])) for r in x]
        if len(x) < 100 or stamp(x[-1][0]) < days[0]:
            break
        after = x[-1][0]
    return table(rates, bars, days)


def history(kraken, okx, first):
    """Denní tabulka jedné mince od dne `first`: sazby obou burz, cena obou burz na začátku dne a obrat Krakenu předchozího dne."""
    k, o = kraken_days(kraken, first), okx_days(okx, first)
    return pd.DataFrame(dict(kraken=k.rate, okx=o.rate, pk=k.price, po=o.price, usd=k.usd))


def choose(held, edge, allowed):
    """Nová sestava párů. edge = roční rozdíl sazeb mincí, allowed = mince, které jdou obchodovat."""
    order = sorted((b for b in allowed if np.isfinite(edge.get(b, np.nan))), key=lambda b: -edge[b])
    keep = [b for b in held if b in order[:RANK] and edge[b] > STAY]
    return keep + [b for b in order if b not in keep and edge[b] > ENTER][:COUNT - len(keep)]


def advance(s, tables, cost, today):
    """Doplní do stavu všechny ukončené dny. tables = {mince: denní tabulka z `history`}, cost = {mince: náklad jedné výměny jako podíl pozice}."""
    day = pd.Timestamp(s["day"]) + pd.Timedelta(days=1) if s["day"] else pd.Timestamp(s["start"])
    while day + pd.Timedelta(days=1) <= today:
        nxt, spent = day + pd.Timedelta(days=1), 0.0
        if day.dayofweek == 0 or not s["day"]:
            edge, allowed = {}, []
            for b, t in tables.items():
                past = t[(t.index < day) & (t.index >= day - pd.Timedelta(days=WINDOW))]
                gap = (past.okx - past.kraken).dropna()
                if len(gap) >= 10 and day in t.index and nxt in t.index and np.isfinite(t.pk.get(day, np.nan)) and np.isfinite(t.po.get(day, np.nan)):
                    edge[b] = float(gap.mean() * 365)
                    if b in cost and t.usd[t.index <= day].tail(30).median() >= TURNOVER:
                        allowed.append(b)
            new = choose(s["held"], edge, allowed)
            moved = set(new) ^ set(s["held"])
            spent = sum(SHARE * cost.get(b, .003) for b in moved)
            s["trades"] += 2 * len(moved)
            s["held"], s["edge"] = new, {b: round(edge[b], 4) for b in new}
        fund = price = 0.0
        for b in s["held"]:
            t = tables.get(b)
            if t is None or day not in t.index or nxt not in t.index:
                continue
            a, z = t.loc[day], t.loc[nxt]
            fund += SHARE * (np.nan_to_num(a.okx) - np.nan_to_num(a.kraken))
            if np.isfinite([a.pk, a.po, z.pk, z.po]).all():
                price += SHARE * ((z.pk / a.pk - 1) - (z.po / a.po - 1))
        e = s["equity"]
        s["equity"] = e * (1 + fund + price - spent)
        for k, v in (("funding", fund), ("basis", price), ("costs", spent)):
            s[k] += e * v
        s["peak"] = max(s["peak"], s["equity"])
        s["rows"].append([str(day.date()), round(s["equity"], 4), round(e * fund, 5), round(e * price, 5), round(e * spent, 5), " ".join(s["held"])])
        s["day"], day = str(day.date()), nxt
    return s


def report(s):
    n = lambda v, k=2: f"{v:,.{k}f}".replace(",", " ").replace(".", ",").replace("-", "−")
    out = ["# Virtuální účet 160: rozdíl financování", "", f"Stav po dni {s['day']}. Běží od {s['start']}. Žádné skutečné pokyny ani klíče. Pravidla jsou v PLAN160.md.", "",
           "| | |", "|---|---:|", f"| Hodnota účtu | {n(s['equity'])} USD |", f"| Výsledek od začátku | {n((s['equity'] / CAPITAL - 1) * 100)} % |", f"| Největší propad | {n(max(1 - r[1] / max(q[1] for q in s['rows'][:i + 1] + [[0, CAPITAL]]) for i, r in enumerate(s['rows'])) * 100) if s['rows'] else '0,00'} % |",
           f"| Inkasované financování | {n(s['funding'])} USD |", f"| Kolísání rozdílu cen mezi burzami | {n(s['basis'])} USD |", f"| Náklady | {n(-s['costs'])} USD |", f"| Výměn pozic | {s['trades']} |", "",
           "## Držené páry", "", "Každý pár je koupený na Krakenu a prodaný nakrátko na OKX, pětina účtu na každé straně.", "", "| Mince | Rozdíl sazeb za 14 dní, ročně |", "|---|---:|"]
    out += [f"| {b} | {n(s['edge'].get(b, 0) * 100, 1)} % |" for b in s["held"]]
    out += ["", "## Poslední dny", "", "| Den | Hodnota | Financování | Rozdíl cen | Náklady |", "|---|---:|---:|---:|---:|"] + [f"| {d} | {n(e)} | {n(f, 3)} | {n(p, 3)} | {n(-c or 0.0, 3)} |" for d, e, f, p, c, _ in s["rows"][-14:]]
    return "\n".join(out) + "\n"


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--box", required=True)
    a.add_argument("--begin", default="2026-12-23", help="první den nového účtu")
    a = a.parse_args()
    box, today = Path(a.box), pd.Timestamp.now("UTC").tz_localize(None).normalize()
    box.mkdir(parents=True, exist_ok=True)
    file = box / "state.json"
    s = json.loads(file.read_text(encoding="utf-8")) if file.exists() else dict(start=a.begin, day=None, equity=CAPITAL, peak=CAPITAL, held=[], edge={}, funding=0.0, basis=0.0, costs=0.0, trades=0, rows=[])
    last = pd.Timestamp(s["day"] or s["start"])
    if last + pd.Timedelta(days=1 if s["day"] else 0) + pd.Timedelta(days=1) > today:
        print("160: žádný nový ukončený den")
        return
    listed = pairs()
    want = {b: v for b, v in listed.items() if b in s["held"] or v[4] >= TURNOVER / 3 and v[3] <= NARROW * 1.5}
    first = (last - pd.Timedelta(days=45)).normalize()
    with ThreadPoolExecutor(3) as ex:
        tables = dict(zip(want, ex.map(lambda v: history(v[0], v[1], first), want.values())))
    cost = {b: 2 * FEE + np.nan_to_num(v[2], nan=.001) + v[3] for b, v in want.items() if v[3] <= NARROW}
    s = advance(s, tables, cost, today)
    tmp = file.with_suffix(".tmp")
    tmp.write_text(json.dumps(s, indent=1), encoding="utf-8")
    tmp.replace(file)
    pd.DataFrame(s["rows"], columns=["den", "hodnota", "financovani", "rozdil_cen", "naklady", "pary"]).to_csv(box / "equity.csv", index=False)
    (box / "stav.md").write_text(report(s), encoding="utf-8")
    print("160 do", s["day"], "| účet", round(s["equity"], 3), "| páry", " ".join(s["held"]), "| financování", round(s["funding"], 3))


if __name__ == "__main__":
    main()
