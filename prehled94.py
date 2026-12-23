"""Přehled všech virtuálních účtů pro úvodní stránku větve ucet94: tabulka a graf.

    python prehled94.py ucet94
"""
import json, sys
from pathlib import Path
import numpy as np
import pandas as pd
from hodnoceni94 import account

# Pořadí i barvy jsou pevné, aby účet neměnil barvu podle toho, které další zrovna existují.
LINES = {"94": ("hlavní verze", "#257de0", "#338ced"), "94x2": ("94 s dvojnásobnými pozicemi", "#f47230", "#e76624"), "93": ("kontrolní, bez zajištění trhu", "#00b894", "#00a888"),
         "97": ("vyzyvatel, učí se z více dat", "#f2a600", "#d28e05"), "99": ("vyzyvatel, navíc nové kontrakty", "#ee7fac", "#e24d8b"),
         "97EU": ("97 na cenách Krakenu, 1,5násobné pozice", "#008a17", "#0aac23"),
         "97EU100": ("totéž se 100 USD", "#6a4ce2", "#9887ef"),
         "94C": ("94 se signálem z Coinbase", "#257de0", "#338ced"), "97EU100C": ("97EU100 se signálem z Coinbase", "#6a4ce2", "#9887ef"),
         "97EU2C": ("97EU100C na Krakenu a OKX zároveň", "#008a17", "#0aac23")}     # čárkovaně, barva podle původní verze
WATCHED = "97EU100"                                         # účet, jehož portfolio je vidět rovnou na úvodní stránce


def number(v, digits=2):
    return f"{v:,.{digits}f}".replace(",", "\u00a0").replace(".", ",").replace("-", "−")


def date(d):
    return f"{d.day}. {d.month}. {d.year}"


def percent(v):
    return ("+" if v > 0 else "") + number(v * 100) + "\u00a0%"


def load(box):
    """{verze: (denní hodnota, všechna ocenění, počet obchodů, počáteční kapitál)}"""
    out = {}
    for name in LINES:
        folder = Path(box) / name
        if (folder / "state.json").exists() and (folder / "equity.csv").exists():
            state = json.loads((folder / "state.json").read_text(encoding="utf-8"))
            daily, _, raw = account(folder)
            out[name] = daily, raw, state["trades"], state.get("capital", 10_000.0)
    return out


def ticks(low, high, count=4):
    step = 10 ** np.floor(np.log10((high - low) / count))
    step = next(step * k for k in (1, 2, 2.5, 5, 10) if (high - low) / (step * k) <= count)
    return np.arange(np.floor(low / step), np.ceil(high / step) + 1) * step


def chart(data, width=720, height=360):
    """Změna hodnoty od začátku v procentech. Barvy se řídí světlým nebo tmavým režimem zařízení."""
    first = min(d[0].index[0] for d in data.values()) - pd.Timedelta(days=1)
    curves = {k: pd.concat([pd.Series([0.0], [first]), (d[0] / d[3] - 1) * 100]) for k, d in data.items()}
    marks = ticks(min(c.min() for c in curves.values()), max(max(c.max() for c in curves.values()), .1))
    left, right, top, bottom = 58, width - 16, 84, height - 34
    last = max(c.index[-1] for c in curves.values())
    x = lambda d: left + (d - first) / (last - first) * (right - left)
    y = lambda v: bottom - (v - marks[0]) / (marks[-1] - marks[0]) * (bottom - top)
    css = "".join(f".s{i}{{stroke:{a[1]}{';stroke-dasharray:7 5' if k.endswith('C') else ''}}}" for i, (k, a) in enumerate(LINES.items()))
    dark = "".join(f".s{i}{{stroke:{a[2]}}}" for i, a in enumerate(LINES.values()))
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-label="Vývoj virtuálních účtů v procentech od začátku">',
           f"<style>text{{font:15px system-ui,sans-serif;fill:#666}}.b{{fill:#fff}}.g{{stroke:#e7e7e7}}.z{{stroke:#c2c2c2}}path,.k{{fill:none;stroke-width:2;stroke-linejoin:round;stroke-linecap:round}}.main{{stroke-width:3.5}}{css}"
           f"@media(prefers-color-scheme:dark){{text{{fill:#9c9c9c}}.b{{fill:#191919}}.g{{stroke:#303030}}.z{{stroke:#474747}}{dark}}}</style>", f'<rect class="b" width="{width}" height="{height}" rx="8"/>']
    spot, line = 16, 26
    for i, name in enumerate(LINES):                        # legenda, co se nevejde, jde na druhý řádek
        if name in curves:
            wide = 48 + 9 * len(name) + 12
            if spot + wide > width:
                spot, line = 16, line + 24
            out.append(f'<line class="k s{i}{" main" if name == "94" else ""}" x1="{spot}" x2="{spot + 22}" y1="{line}" y2="{line}"/><text x="{spot + 29}" y="{line + 5}">{name}</text>')
            spot += wide
    for v in marks:
        out.append(f'<line class="{"z" if abs(v) < 1e-9 else "g"}" x1="{left}" x2="{right}" y1="{y(v):.1f}" y2="{y(v):.1f}"/><text x="{left - 8}" y="{y(v) + 5:.1f}" text-anchor="end">{number(v, 0 if marks[1] - marks[0] >= 1 else 1)} %</text>')
    out.append(f'<text x="{left}" y="{height - 10}">{date(first + pd.Timedelta(days=1))}</text><text x="{right}" y="{height - 10}" text-anchor="end">{date(last)}</text>')
    for i, name in reversed(list(enumerate(LINES))):        # hlavní verze nahoře
        if name in curves:
            out.append(f'<path class="s{i}{" main" if name == "94" else ""}" d="M' + "L".join(f"{x(d):.1f},{y(v):.1f}" for d, v in curves[name].items()) + '"/>')
    return "\n".join(out + ["</svg>"]) + "\n"


def page(data):
    main = data["94"]
    day, days = main[0].index[-1], len(main[0])
    out = ["# Virtuální účty bota", "", f"Stav na konci dne {date(day)}, {days}. den zkoušky. Účty začaly s 10 000 USDT, účty 97EU100, 97EU100C a 97EU2C se 100 USD. Žádné skutečné obchody.", ""]
    if days > 1:
        out += ["![Vývoj účtů](vyvoj.svg)", ""]
    out += ["| Účet | Hodnota | Výsledek | Největší propad | Obchodů |", "|---|---:|---:|---:|---:|"]
    for name, (daily, raw, trades, start) in data.items():
        path = np.concatenate([[start], raw.equity.to_numpy()])
        fall = (1 - path / np.maximum.accumulate(path)).max()
        label = f"**[{name}]({name}/stav.md)**" if name == "94" else f"[{name}]({name}/stav.md)"
        out.append(f"| {label}, {LINES[name][0]} | {number(daily.iloc[-1])} | {percent(daily.iloc[-1] / start - 1)} | {number(fall * 100)} % | {number(trades, 0)} |")
    btc = main[1].btc
    out += [f"| Držení BTC pro srovnání | {number(1e4 * btc.iloc[-1] / btc.iloc[0])} | {percent(btc.iloc[-1] / btc.iloc[0] - 1)} | | |", ""]
    late = [k for k, d in data.items() if d[0].index[-1] < day]
    if late:
        out += ["**Pozor:** účet " + ", ".join(late) + " má zpoždění proti hlavní verzi.", ""]
    same = [k for k, d in data.items() if k != "94" and len(d[0]) == days and np.allclose(d[0], main[0])]
    if same:
        out += ["Účet " + ", ".join(same) + " je zatím shodný s 94, jeho čára se v grafu kryje s hlavní verzí.", ""]
    out += ["První měsíce ukazují hlavně náhodu. Hodnotí se 23. června a 23. prosince 2027 podle předem zapsaných podmínek.", ""]
    return "\n".join(out)


def portfolio(folder, show=5):
    """Co účet právě drží a co naposledy obchodoval."""
    folder = Path(folder)
    s, trades = json.loads((folder / "state.json").read_text(encoding="utf-8")), pd.read_csv(folder / "trades.csv")
    name = lambda a: a.removesuffix("USDT")
    held = pd.Series({name(a): q * s["marks"][a] for a, q in s["units"].items()}, dtype=float).sort_values(ascending=False)
    gain = pd.Series({name(a): (s["marks"][a] - s["entry"][a]) * q for a, q in s["units"].items()}, dtype=float)
    long, short = held[held > 0], held[held < 0]
    out = [f"## Portfolio účtu {folder.name}", "", f"Drží {len(long)} mincí koupených za {number(long.sum())} USD a {len(short)} prodaných nakrátko za {number(-short.sum())} USD. Otevřené pozice jsou teď {'v zisku' if gain.sum() >= 0 else 've ztrátě'} {number(abs(gain.sum()))} USD.", "",
           "| Největší nákupy | USD | Zisk | Největší prodeje nakrátko | USD | Zisk |", "|---|---:|---:|---|---:|---:|"]
    cell = lambda x, k: f"{x.index[k]} | {number(abs(x.iloc[k]))} | {number(gain[x.index[k]])}" if k < len(x) else "| |"
    out += [f"| {cell(long, k)} | {cell(short[::-1], k)} |" for k in range(min(show, max(len(long), len(short))))]
    day = trades.utc.str[:10].max()
    last = trades[trades.utc.str[:10] == day].sort_values("value", ascending=False)
    out += ["", f"Poslední obchody {date(pd.Timestamp(day))}: {len(last)}, dohromady za {number(last.value.sum())} USD. Největší: " + ", ".join(f"{t.side} {name(t.symbol)} za {number(t.value)}" for t in last.head(show).itertuples()) + ".", "",
            f"[Všechny pozice a poslední dny]({folder.name}/stav.md) · [všechny obchody]({folder.name}/trades.csv)", ""]
    return "\n".join(out)


def main():
    box = Path(sys.argv[1])
    data = load(box)
    if "94" not in data:
        print("Účet ještě nemá první den.")
        return
    if len(data["94"][0]) > 1:
        (box / "vyvoj.svg").write_text(chart(data), encoding="utf-8")
    text = page(data)
    if WATCHED in data:
        text += "\n" + portfolio(box / WATCHED)
    for name, title, where in (("160", "dvou burz", "koupených na Krakenu a prodaných nakrátko na OKX"), ("167", "pěti burz", "koupených na jedné burze a prodaných nakrátko na jiné")):
        other = box / name / "state.json"
        if other.exists():                                  # účet jiného druhu, do grafu nepatří
            s = json.loads(other.read_text(encoding="utf-8"))
            text += f"\n## Účet {name}: rozdíl financování {title}\n\nHodnota {number(s['equity'])} USD, výsledek {percent(s['equity'] / 100 - 1)} od {date(pd.Timestamp(s['start']))}. Drží {len(s['held'])} párů {where}. [Podrobnosti]({name}/stav.md)\n"
    (box / "README.md").write_text(text, encoding="utf-8")
    print("přehled", ", ".join(data))


if __name__ == "__main__":
    main()
