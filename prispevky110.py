"""Pokus 110: jde vydělat na reakci trhu na příspěvky Trumpa a Muska, když je uvidíme se zpožděním? Pravidla jsou v PLAN110.md.

    python prispevky110.py ceny                  stáhne minutové ceny z veřejného archivu Binance
    python prispevky110.py prispevky TRUMP MUSK  převede stažené archivy (složka .jsonl, soubor .csv) na jednu tabulku
    python prispevky110.py                       vývoj do konce roku 2025
    python prispevky110.py --potvrdit T|M|J      jediné otevření roku 2026 pro variantu, která prošla

Texty příspěvků se do repozitáře neukládají, zůstávají v data/.
"""
import csv, io, json, re, sys, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import pandas as pd
import requests

BOX = Path(__file__).resolve().parent / "data" / "lab95" / "p110"
COINS = ("BTC", "ETH", "SOL", "XRP", "ADA", "DOGE")
START, END, SPLIT = pd.Timestamp("2020-01-01"), pd.Timestamp("2026-12-22"), pd.Timestamp("2026-01-01")
DAY = 1440
TOPICS = {
    "cla": r"tariffs?|trade deal|trade war|china|xi|import duties|reciprocal|liberation day",
    "sazby": r"fed|federal reserve|powell|interest rates?|rate cuts?|inflation",
    "valka": r"iran|israel|russia|ukraine|putin|ceasefire|missiles?|bomb(?:s|ed|ing)?|strikes?|war|military|nuclear",
    "krypto": r"crypto\w*|bitcoin|btc|ethereum|xrp|solana|cardano|digital assets?|stablecoins?|genius act|strategic reserve",
    "trhy": r"stock market|stocks|dow|s&p|nasdaq|time to buy|economy|recession|oil",
}
DOGE, COIN = r"doge|dogecoin|shiba", r"dogecoin|shiba|doge ?coins?"
OFFICE = pd.Timestamp("2024-11-12")     # od tohoto dne je DOGE hlavně název vládního úřadu, potom se počítá jen zmínka o minci
NAMED = {"BTC": r"bitcoin|btc", "ETH": r"ethereum", "SOL": r"solana", "XRP": r"xrp", "ADA": r"cardano", "DOGE": r"dogecoin|doge"}
FAMOUS = pd.to_datetime(["2025-03-02 15:24", "2025-04-09 17:18", "2025-10-10 14:57", "2025-10-10 20:50", "2026-03-23 11:05"])
FEE, SLIP = .0005, {"bezne": .0003, "horsi": .0010}


# Data ---------------------------------------------------------------------------------------------------------------
def prices():
    BOX.mkdir(parents=True, exist_ok=True)
    minutes = int((END - START) / pd.Timedelta(minutes=1))
    http = requests.Session()

    def one(job):
        coin, kind, label = job
        r = http.get(f"https://data.binance.vision/data/futures/um/{kind}/klines/{coin}USDT/1m/{coin}USDT-1m-{label}.zip", timeout=60)
        if r.status_code == 404:
            return coin, None
        r.raise_for_status()
        with zipfile.ZipFile(io.BytesIO(r.content)) as z:
            a = pd.read_csv(z.open(z.namelist()[0]), header=None, usecols=[0, 1, 4], dtype=str)
        return coin, a[a[0].str.isdigit()].astype(float).to_numpy()

    for coin in COINS:
        f = BOX / f"{coin}.npy"
        if f.exists():
            continue
        out = np.full((minutes, 2), np.nan)                                             # otevření a zavření minuty
        jobs = [(coin, "monthly", f"{m:%Y-%m}") for m in pd.date_range(START, "2026-11-01", freq="MS")] + [(coin, "daily", f"{d:%Y-%m-%d}") for d in pd.date_range("2026-12-01", END - pd.Timedelta(days=1))]
        with ThreadPoolExecutor(6) as pool:
            for _, a in pool.map(one, jobs):
                if a is not None:
                    k = ((a[:, 0] / 1000 - START.timestamp()) // 60).astype(int)
                    out[k] = a[:, 1:]
        np.save(f, out)
        print(coin, f"minut {np.isfinite(out[:, 1]).sum():,}", flush=True)


def posts(trump, musk):
    """Jen původní příspěvky s textem. Čas se bere z archivu a u obou se shoduje s číslem příspěvku."""
    rows = []
    for f in sorted(Path(trump).glob("*.jsonl")):
        for line in f.open(encoding="utf-8"):
            x = json.loads(line)
            text = re.sub(r"https?://\S+", " ", x.get("content_text") or "").strip()
            if x["kind"] != "reblog" and x["kind"] != "repost" and text and not text.startswith("RT"):
                rows.append(("Trump", x["created_at_utc"], text))
    for x in csv.DictReader(open(musk, encoding="utf-8")):
        text = re.sub(r"https?://\S+", " ", x["Text"] or "").strip()
        if text and not text.startswith("RT @"):
            rows.append(("Musk", pd.to_datetime(x["Date"], format="%a %b %d %H:%M:%S UTC %Y", utc=True).isoformat(), text))
    t = pd.DataFrame(rows, columns=["kdo", "cas", "text"])
    t["cas"] = pd.to_datetime(t.cas, utc=True, format="ISO8601").dt.tz_localize(None)
    low = t.text.str.lower()
    has = lambda words: low.str.contains(rf"(?<![\w$])(?:{words})(?!\w)", regex=True)
    for k, words in TOPICS.items():
        t[k] = has(words)
    t["doge"] = np.where(t.cas < OFFICE, has(DOGE), has(COIN))
    for k, words in NAMED.items():
        t["m_" + k] = t.doge if k == "DOGE" else has(words)
    t = t[t.cas >= START].sort_values("cas").reset_index(drop=True)
    BOX.mkdir(parents=True, exist_ok=True)
    t.to_pickle(BOX / "prispevky.pkl")
    print(t.groupby("kdo").size().to_dict())
    print(t[t.kdo == "Trump"].groupby(t.cas.dt.year)[list(TOPICS)].sum().to_string())
    print("Musk doge po letech", t[(t.kdo == "Musk") & t.doge].groupby(t.cas.dt.year).size().to_dict())


# Měření -------------------------------------------------------------------------------------------------------------
class Market:
    def __init__(self):
        self.open, self.close = {}, {}
        for c in COINS:
            a = np.load(BOX / f"{c}.npy")
            self.open[c], self.close[c] = a[:, 0], pd.Series(a[:, 1]).ffill(limit=5).to_numpy()
        self.n = len(self.open["BTC"])
        self.cache = {}

    def sigma(self, coin, wait):
        """Běžné kolísání úseku dlouhého `wait` minut za předchozích 24 hodin."""
        if (coin, wait) not in self.cache:
            p = np.log(self.close[coin])
            r = pd.Series(p).diff(wait)
            self.cache[coin, wait] = np.sqrt((r ** 2).rolling(DAY, min_periods=DAY // 2).mean()).to_numpy()
        return self.cache[coin, wait]

    def moves(self, coins, at, wait, hold):
        """Pro minuty `at` (minuta příspěvku): reakce v násobcích kolísání a výnos po vstupu. Průměr zvolených mincí.

        Poslední cena před příspěvkem je zavření minuty at - 1. Příspěvek padl během minuty at, reakce se měří do zavření minuty at + wait
        a vstupuje se na otevření minuty další. Od příspěvku tak vždy uplyne aspoň `wait` minut."""
        at = np.asarray(at)
        react, gain, scale = [], [], []
        for c in coins:
            before, seen = np.log(self.close[c][at - 1]), np.log(self.close[c][at + wait])
            enter, leave = self.open[c][at + wait + 1], self.open[c][np.minimum(at + wait + 1 + hold, self.n - 1)]
            react.append(seen - before)
            scale.append(self.sigma(c, wait + 1)[at - 1])
            gain.append(leave / enter - 1)
        react, scale = np.mean(react, 0), np.mean(scale, 0)
        return react, react / scale, np.mean(gain, 0)


def minute(t):
    return ((t - START) / pd.Timedelta(minutes=1)).astype(int).to_numpy() if hasattr(t, "astype") else int((t - START) / pd.Timedelta(minutes=1))


def events(t, gap=60):
    """První příspěvek ve skupině: další do `gap` minut po předchozím vybraném se nepočítá jako nová událost."""
    out, last = [], None
    for k in t.cas:
        if last is None or k - last > pd.Timedelta(minutes=gap):
            out.append(k)
        last = k
    return pd.DatetimeIndex(out)


def busy(m, t, name):
    """Minuty do dvou hodin od kteréhokoli příspěvku, který by pravidlo mohlo vybrat."""
    flag = (t.kdo == "Trump") & t[list(TOPICS)].any(axis=1) | t.doge | t[["m_" + c for c in NAMED]].any(axis=1)
    edge = np.zeros(m.n + 1, int)
    at = np.array([minute(x) for x in t.cas[flag] if x < END])
    np.add.at(edge, np.maximum(at - 120, 0), 1), np.add.at(edge, np.minimum(at + 120, m.n), -1)
    return np.cumsum(edge)[:-1] > 0


def chosen(t, name):
    """Události a mince varianty."""
    if name == "T":
        return [(events(t[(t.kdo == "Trump") & t[list(TOPICS)].any(axis=1)]), ("BTC", "ETH"))]
    if name == "M":
        return [(events(t[(t.kdo == "Musk") & t.doge]), ("DOGE",))]
    return [(events(t[t["m_" + c]]), (c,)) for c in NAMED]


def sample(m, times, coins, wait, hold, limit=2.0):
    """Události s dost velkou reakcí: čas, směr, hrubý výnos ve směru reakce."""
    at = np.array([minute(x) for x in times], int)
    at = at[(at > 2 * DAY) & (at + wait + hold + 1 < m.n)]
    react, size, gain = m.moves(coins, at, wait, hold)
    good = np.isfinite(size) & np.isfinite(gain)
    big = good & (np.abs(size) >= limit)
    return pd.DataFrame(dict(minuta=at[big], cas=START + pd.to_timedelta(at[big], unit="m"), smer=np.sign(react[big]), sila=np.abs(size[big]), hruby=np.sign(react[big]) * gain[big], mince="+".join(coins))), good.sum()


def controls(m, e, taken, coins, wait, hold, count=20, seed=110):
    """Ke každé události okamžiky stejného měsíce a hodiny se stejně velkou reakcí bez vybraného příspěvku v okolí dvou hodin."""
    rng, out = np.random.default_rng(seed), []
    for _, x in e.iterrows():
        month = x.cas.to_period("M")
        first, last = minute(month.start_time), min(minute(month.end_time.floor("min")), m.n - wait - hold - 2)
        at = np.arange(max(first, 2 * DAY), last)
        at = at[(at // 60 % 24 == x.minuta // 60 % 24) & ~taken[at]]
        react, size, gain = m.moves(coins, at, wait, hold)
        size = np.abs(size)
        ok = np.isfinite(size) & np.isfinite(gain) & (size >= 2)
        at, react, size, gain = at[ok], react[ok], size[ok], gain[ok]
        if len(at) == 0:
            out.append(np.nan)
            continue
        near = np.argsort(np.abs(np.log(size / x.sila)))[:5 * count]
        pick = rng.choice(near, min(count, len(near)), replace=False)
        out.append(float(np.mean(np.sign(react[pick]) * gain[pick])))
    return np.array(out)


def boot(a, days, draws=20_000, seed=110):
    """Pravděpodobnost, že průměr není kladný. Losují se celé dny, protože události jednoho dne spolu souvisejí."""
    g = pd.DataFrame(dict(a=np.asarray(a), d=np.asarray(days))).dropna().groupby("d").a.agg(["sum", "size"]).to_numpy()
    k = np.random.default_rng(seed).integers(0, len(g), (draws, len(g)))
    return float((g[k, 0].sum(1) / g[k, 1].sum(1) <= 0).mean())


def variant(m, t, name, wait=2, hold=60, first=START, last=SPLIT, full=True):
    parts, seen = [], 0
    for times, coins in chosen(t, name):
        times = times[(times >= first) & (times < last)]
        e, n = sample(m, times, coins, wait, hold)
        seen += n
        if full and len(e):
            e["nahoda"] = controls(m, e, busy(m, t, name), coins, wait, hold)
        parts.append(e)
    parts = [p for p in parts if len(p)]
    return (pd.concat(parts, ignore_index=True).sort_values("minuta") if parts else pd.DataFrame()), seen


def describe(e, seen):
    cost = {k: 2 * (FEE + s) for k, s in SLIP.items()}
    days = e.cas.dt.date
    out = dict(udalosti=seen, s_reakci=len(e), hruby=e.hruby.mean(), median=e.hruby.median(), uspech=(e.hruby > cost["bezne"]).mean())
    for k, c in cost.items():
        out[f"cisty_{k}"], out[f"proti_{k}"] = e.hruby.mean() - c, -e.hruby.mean() - c
    out["p_sledovat"], out["p_proti"] = boot(e.hruby - cost["horsi"], days), boot(-e.hruby - cost["horsi"], days)
    if "nahoda" in e:
        d = e.hruby - e.nahoda
        out |= dict(bez_prispevku=e.nahoda.mean(), rozdil=d.mean(), p_rozdil=boot(d, days), p_rozdil_proti=boot(-d, days))
    order = np.sort(e.hruby)
    out |= dict(bez_5_nej=order[:-5].mean() if len(e) > 5 else np.nan, bez_5_nejhorsich=order[5:].mean() if len(e) > 5 else np.nan)
    near = np.array([np.abs((FAMOUS - c).total_seconds()).min() < 5400 for c in e.cas])
    return out | dict(bez_slavnych=e.hruby[~near].mean())


def impact(m, t, last=SPLIT):
    """Hýbe příspěvek trhem vůbec? Podíl událostí s velkým pohybem do 2, 15 a 60 minut proti všem ostatním minutám stejných hodin."""
    rows = []
    for who, name, coins in (("Trump, všechna témata", "T", ("BTC", "ETH")), ("Musk, doge", "M", ("DOGE",))):
        times = chosen(t, name)[0][0]
        at = np.array([minute(x) for x in times if x < last])
        at = at[at > 2 * DAY]
        rng = np.random.default_rng(1)
        other = np.concatenate([at + s * 7 * DAY for s in (-3, -2, -1, 1, 2, 3)])       # stejný den v týdnu a stejná minuta o týdny vedle
        other = other[(other > 2 * DAY) & (other < minute(last) - 100)]
        for wait in (2, 15, 60):
            a, b = (np.abs(m.moves(coins, k, wait, 1)[1]) for k in (at, other))
            a, b = a[np.isfinite(a)], b[np.isfinite(b)]
            rows.append(dict(kdo=who, minut=wait, udalosti=len(a), velky_pohyb=(a >= 3).mean(), jindy=(b >= 3).mean()))
    for topic in TOPICS:
        times = events(t[(t.kdo == "Trump") & t[topic]])
        at = np.array([minute(x) for x in times if x < last])
        other = np.concatenate([at + s * 7 * DAY for s in (-3, -2, -1, 1, 2, 3)])
        other = other[(other > 2 * DAY) & (other < minute(last) - 100)]
        a, b = (np.abs(m.moves(("BTC", "ETH"), k, 15, 1)[1]) for k in (at[at > 2 * DAY], other))
        a, b = a[np.isfinite(a)], b[np.isfinite(b)]
        rows.append(dict(kdo="Trump, " + topic, minut=15, udalosti=len(a), velky_pohyb=(a >= 3).mean(), jindy=(b >= 3).mean()))
    return pd.DataFrame(rows)


def main():
    pd.set_option("display.width", 250), pd.set_option("display.max_columns", 40)
    m, t = Market(), pd.read_pickle(BOX / "prispevky.pkl")
    if "--potvrdit" in sys.argv:
        name = sys.argv[sys.argv.index("--potvrdit") + 1]
        for label, a, b in (("rok 2026", SPLIT, END), ("do července 2026", SPLIT, pd.Timestamp("2026-08-01")), ("od srpna 2026", pd.Timestamp("2026-08-01"), END)):
            print(label, {k: round(float(v), 5) for k, v in describe(*variant(m, t, name, first=a, last=b)).items()})
        return
    print("Jak často se trh pohne aspoň o trojnásobek běžného kolísání\n", impact(m, t).round(3).to_string(index=False), flush=True)
    rows = []
    for name in "TMJ":
        e, seen = variant(m, t, name)
        e.to_csv(BOX / f"udalosti-{name}.csv", index=False)
        rows.append(dict(varianta=name) | describe(e, seen))
    print("\nHlavní varianty: zpoždění 2 minuty, držení 60 minut, do konce roku 2025\n", pd.DataFrame(rows).set_index("varianta").T.round(5).to_string(), flush=True)
    for name in "TMJ":
        g = pd.DataFrame({(w, h): variant(m, t, name, w, h, full=False)[0].hruby.agg(["size", "mean"]) for w in (1, 2, 5, 15) for h in (15, 60, 240, 1440)}).T
        print(f"\n{name}: přehled, hrubý výnos ve směru reakce v % (jen pro přehled, nevybírá se)\n", (g["mean"].unstack() * 100).round(2).to_string(), "\npočty", g["size"].unstack()[60].astype(int).to_dict(), flush=True)


if __name__ == "__main__":
    if "ceny" in sys.argv:
        prices()
    elif "prispevky" in sys.argv:
        posts(sys.argv[2], sys.argv[3])
    else:
        main()
