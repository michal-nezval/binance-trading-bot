"""Denní porovnání bota v počítači se stejnou verzí v cloudu. Volají ho bot94.py a eu_bot.py, sama se nespouští.

Cloud počítá tentýž den znovu z archivů, tedy z jiných dat a s předpokládaným skluzem. Když se cíle liší, je někde chyba.
Když se liší skluz, ukazuje to, kolik stojí skutečné knihy proti předpokladu. Kontrola obchody nijak neovlivňuje."""
import io, json, time
import pandas as pd
import requests

URL = "https://raw.githubusercontent.com/michal-nezval/binance-trading-bot/ucet94/{}/{}"
ALLOWED = .05                   # o kolik se smějí lišit cíle, jako podíl hrubé expozice
EVERY, BACK = 3600, 14          # jak často se ptát cloudu a kolik dní zpátky doplnit
DAY = 86_400_000


def fetch(version, name):
    """Soubor účtu v cloudu, None když ještě není."""
    r = requests.get(URL.format(version, name), timeout=10, headers={"User-Agent": "paper-bot"})
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return r.text


def compare(day, own, cloud, trades, others, equity, value):
    """Porovnání jednoho dne. own a cloud jsou cílové váhy, trades a others obchody, equity a value hodnoty účtu v čase (počítač, cloud)."""
    names = set(own) | set(cloud)
    gap = {a: own.get(a, 0.0) - cloud.get(a, 0.0) for a in names}
    gross = max(sum(map(abs, cloud.values())), 1e-9)
    start = int(pd.Timestamp(day, tz="UTC").timestamp() * 1000)
    out = dict(rozdil=round(sum(map(abs, gap.values())) / gross, 4), minci=len(names), nejvic=[[a, round(gap[a], 4)] for a in sorted(names, key=lambda a: -abs(gap[a]))[:3] if abs(gap[a]) > 5e-4])
    out["v_poradku"] = out["rozdil"] <= ALLOWED
    for key, t in (("skluz", trades), ("skluz_cloud", others)):
        t = t[(t.time >= start) & (t.time < start + DAY)]
        out[key] = round(float((t.slip_bp * t.value).sum() / t.value.sum()), 2) if len(t) and t.value.sum() > 0 else None
        out[key.replace("skluz", "obchodu")] = len(t)
    for key, e in (("vynos", equity), ("vynos_cloud", value)):
        edge = [e[e.time <= start + d + 90_000] for d in (0, DAY)]              # poslední hodnota před obměnou: cloud oceňuje v 0:01, obchoduje ve 0:03
        whole = all(len(q) for q in edge) and edge[0].time.iloc[-1] >= start - 3_600_000 and edge[1].time.iloc[-1] >= start + DAY - 3 * 3_600_000
        out[key] = round(float(edge[1].equity.iloc[-1] / edge[0].equity.iloc[-1] - 1), 5) if whole else None
    return out


def text(day, r):
    """Jedna věta na stránku portfolia."""
    n = lambda v, k=1: f"{v:.{k}f}".replace(".", ",").replace("-", "−")
    out = f"Kontrola s cloudem za {pd.Timestamp(day):%d. %m.}: cíle se liší o {n(r['rozdil'] * 100)} %, " + ("v pořádku." if r["v_poradku"] else "to je moc, pošlete prosím výpis --status.")
    if r.get("skluz") is not None and r.get("skluz_cloud") is not None:
        out += f" Skutečný skluz {n(r['skluz'])} bodu, předpoklad {n(r['skluz_cloud'])}."
    return out


def table(done):
    n = lambda v, k, m=1: "-" if v is None else f"{v * m:.{k}f}".replace(".", ",")       # jen znaky, které zná každá konzole Windows
    rows = [f"| {d} | {n(r['rozdil'], 1, 100)} % | {'ano' if r['v_poradku'] else 'NE: ' + ', '.join(a for a, _ in r['nejvic'])} | {n(r['skluz'], 1)} | {n(r['skluz_cloud'], 1)} | {n(r['vynos'], 2, 100)} % | {n(r['vynos_cloud'], 2, 100)} % |" for d, r in sorted(done.items())[-BACK:]]
    return "\n".join(["## Kontrola s cloudem", "", "| Den | Rozdíl cílů | V pořádku | Skluz tady | Skluz v cloudu | Výnos dne tady | Výnos dne v cloudu |", "|---|---:|---|---:|---:|---:|---:|"] + rows) + "\n"


def check(bot, ask=fetch, clock=time.monotonic):
    """Doplní dny, které už cloud spočítal. Vrátí větu na stránku. Chyba spojení ani dat nesmí bota zdržet, další pokus je za hodinu."""
    file = bot.data / "kontrola.json"
    try:
        done = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    except ValueError:
        done = {}
    try:
        if clock() - getattr(bot, "asked", -EVERY) >= EVERY:
            bot.asked = clock()
            days = [f.stem for f in sorted((bot.data / "decisions").glob("????-??-??.json"))][-BACK:]
            read, cloud = lambda f: pd.read_csv(f, on_bad_lines="skip"), None
            for day in days:
                if day in done:
                    continue
                other = ask(bot.version, f"decisions/{day}.json")
                if other is None:
                    continue
                if cloud is None:
                    cloud = [read(io.StringIO(ask(bot.version, k) or "time,value,slip_bp,equity\n")) for k in ("trades.csv", "equity.csv")]
                own = json.loads((bot.data / "decisions" / f"{day}.json").read_text(encoding="utf-8"))["weights"]
                done[day] = compare(day, own, json.loads(other)["weights"], read(bot.data / "trades.csv"), cloud[0], read(bot.data / "equity.csv"), cloud[1])
            if cloud is not None:
                tmp = file.with_suffix(".tmp")
                tmp.write_text(json.dumps(done, indent=1), encoding="utf-8")
                tmp.replace(file)
                (bot.report / "kontrola.md").write_text(table(done), encoding="utf-8")
    except (OSError, ValueError, KeyError, TypeError, AttributeError, requests.RequestException):
        pass
    return text(*max(done.items())) if done else ""
