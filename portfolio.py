"""Portfolio virtuálního bota jako stránka do prohlížeče. Používají ji bot94.py a eu_bot.py, sama se nespouští."""
from html import escape
import pandas as pd

STYLE = """body{font:16px/1.45 system-ui,sans-serif;max-width:60rem;margin:auto;padding:1rem;background:#fff;color:#191919}
h1{font-size:1.3rem;margin:0}h2{font-size:1.05rem;margin:1.6rem 0 .4rem}.v{font-size:2.4rem;font-weight:650;margin:.2rem 0}.m{color:#666}.u{color:#006c10}.d{color:#b3261e}
.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(17rem,1fr));gap:0 2rem}table{border-collapse:collapse;width:100%}td,th{padding:.2rem .3rem;border-bottom:1px solid #e7e7e7;text-align:right;font-variant-numeric:tabular-nums}
td:first-child,th:first-child{text-align:left}th{font-weight:500;color:#666}svg{width:100%;height:auto}path{fill:none;stroke:#257de0;stroke-width:2.5;stroke-linejoin:round}line{stroke:#c2c2c2}.r{display:flex;justify-content:space-between;font-size:.8rem;margin-bottom:.6rem}
@media(prefers-color-scheme:dark){body{background:#191919;color:#efefef}.m,th{color:#9c9c9c}.u{color:#53c556}.d{color:#ff8a80}td,th{border-color:#303030}path{stroke:#338ced}line{stroke:#474747}}"""


def num(v, k=2, sign=False):
    return (f"{v:+,.{k}f}" if sign else f"{v:,.{k}f}").replace(",", "\u00a0").replace(".", ",").replace("-", "−")


def color(v):
    return "u" if v > 0 else "d" if v < 0 else ""


def clock(v):
    return pd.Timestamp(int(v), unit="ms", tz="UTC").tz_convert("Europe/Prague").strftime("%d. %m. %H:%M")


def curve(at, value, start, unit="USD", width=900, height=220):
    """Hodnota účtu v čase, vodorovná čára je počáteční částka."""
    if len(value) < 2:
        return ""
    step = -(-len(value) // 1500)                       # delší historie se prořídí, poslední bod zůstane
    at, value = at[::-1][::step][::-1], value[::-1][::step][::-1]
    low, high = min(value.min(), start), max(value.max(), start)
    pad = (high - low) * .08 or .01
    low, high = low - pad, high + pad
    x = 8 + (at - at[0]) / (at[-1] - at[0]) * (width - 16)
    y = height - 8 - (value - low) / (high - low) * (height - 16)
    line = height - 8 - (start - low) / (high - low) * (height - 16)
    return (f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Vývoj hodnoty účtu"><line x1="8" x2="{width - 8}" y1="{line:.1f}" y2="{line:.1f}"/><path d="M' + "L".join(f"{a:.1f},{b:.1f}" for a, b in zip(x, y)) + f'"/></svg><div class="m r"><span>{clock(at[0])}</span><span>čára = začátek {num(start, 0)} {unit}</span><span>{clock(at[-1])}</span></div>')


def page(s, equity, trades, stop, version, where, unit="USD", note="", check=""):
    """Portfolio jako stránka do prohlížeče. Den se počítá podle českého času."""
    now, start = s["equity"], s.get("capital", 10_000.0)            # účty založené před 22. prosincem částku zapsanou nemají
    date = pd.to_datetime(equity.time, unit="ms", utc=True).dt.tz_convert("Europe/Prague").dt.date
    today = equity[date == date.iloc[-1]]
    before = equity[equity.time < today.time.iloc[0]].equity
    day = now - (before.iloc[-1] if len(before) else start)
    rows = sorted(((a.removesuffix("USDT"), q * s["marks"][a], (s["marks"][a] - s["entry"][a]) * q) for a, q in s["units"].items()), key=lambda r: -abs(r[1]))
    table = lambda rows: "<table><tr><th>Mince<th>" + unit + "<th>Zisk</tr>" + "".join(f'<tr><td>{escape(a)}<td>{num(abs(v))}<td class="{color(g)}">{num(g, sign=True)}</tr>' for a, v, g in rows) + "</table>"
    long, short = [r for r in rows if r[1] > 0], [r for r in rows if r[1] < 0]
    last = "".join(f"<tr><td>{clock(t.time)}<td>{escape(t.side)}<td>{escape(t.symbol.removesuffix('USDT'))}<td>{num(t.value)}</tr>" for t in trades.iloc[::-1].head(40).itertuples())
    fall = 1 - now / s["peak"]
    halted = "<p class=d><b>Bot je zastavený ochranou účtu.</b></p>" if s["halted"] else ""
    halted += f"<p class=d>{escape(note)}</p>" if note else ""
    # Stránka sama pozná, že ji bot přestal přepisovat.
    halted += f"<p class=d id=old hidden><b>Pozor, bot se od posledního stavu neozval.</b> Podrobnosti jsou v souboru chyba.txt.</p><script>if(Date.now()-{int(s['seen'])}>1200000)document.getElementById('old').hidden=false</script>"
    return (f'<!doctype html><html lang="cs"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><meta http-equiv="refresh" content="60"><title>{num(now)} {unit} · bot {version}</title><style>{STYLE}</style>'
            f'<h1>Virtuální bot {version}</h1><div class="m">Stav {clock(s["seen"])}. Obchody nanečisto na skutečných cenách {where}.</div>{halted}<div class="v">{num(now)} {unit}</div>'
            f'<div>Dnes <b class="{color(day)}">{num(day, sign=True)}</b> · od začátku <b class="{color(now - start)}">{num(now - start, sign=True)} {unit} ({num((now / start - 1) * 100, sign=True)} %)</b> · pokles z maxima {num(fall * 100)} % (při {stop * 100:.0f} % vše zavře)</div>'
            f'{curve(equity.time.to_numpy(float), equity.equity.to_numpy(float), start, unit)}'
            f'<div class="m">Obchodů {s["trades"]} · poplatky {num(s["fees"])} · skluz {num(s["slippage"])} · financování {num(s["funding"], sign=True)} {unit}</div>' + (f'<div class="{"m" if "v pořádku" in check else "d"}">{escape(check)}</div>' if check else "") +
            f'<div class="two"><div><h2>Koupeno: {len(long)} mincí za {num(sum(r[1] for r in long))} {unit}</h2>{table(long)}</div><div><h2>Prodáno nakrátko: {len(short)} mincí za {num(-sum(r[1] for r in short))} {unit}</h2>{table(short)}</div></div>'
            f'<h2>Poslední obchody</h2><table><tr><th>Čas<th>Pokyn<th>Mince<th>{unit}</tr>{last}</table></html>')


def write(bot, where, unit="USD", check=""):
    """Zapíše portfolio.html vedle stav.md. Stránka se vymění najednou, prohlížeč nikdy nenačte půlku."""
    read = lambda name: pd.read_csv(bot.data / name, on_bad_lines="skip").dropna()      # nedopsaný řádek po výpadku proudu
    trades = read("trades.csv") if (bot.data / "trades.csv").exists() else pd.DataFrame(columns=["time", "side", "symbol", "value"])
    old = pd.Timestamp(bot.s["seen"], unit="ms") >= pd.Timestamp(bot.meta["quarter"]) + pd.DateOffset(months=3)
    tmp = bot.report / "portfolio.tmp"
    tmp.write_text(page(bot.s, read("equity.csv"), trades, bot.stop, bot.version, where, unit, "Model je starší než čtvrtletí, stáhněte nový příkazem git pull origin main." if old else "", check), encoding="utf-8")
    try:
        tmp.replace(bot.report / "portfolio.html")
    except PermissionError:                             # soubor zrovna drží prohlížeč nebo antivir, příští průchod je za pět minut
        pass
