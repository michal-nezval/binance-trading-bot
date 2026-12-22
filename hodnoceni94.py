"""Vyhodnotí virtuální účet podle podmínek zapsaných v plan94b.json. Napsáno před prvním dnem zkoušky.

    python hodnoceni94.py data/bot94                     živý účet
    python hodnoceni94.py ucet94/94 --against ucet94/93  účet z archivu a srovnání s kontrolní verzí

Výnos trhu je průměr košem 60 měn z denního archivu, stejný jako ve výzkumu.
"""
import argparse, json
from pathlib import Path
import numpy as np
import pandas as pd
import bot94 as b

RULES = dict(drawdown=.15, weeks=.90, slip=15.0)


def account(folder, start=None, end=None):
    """Hodnota účtu na konci každého dne UTC, obchody a financování."""
    folder = Path(folder)
    e = pd.read_csv(folder / "equity.csv")
    e["at"] = pd.to_datetime(e.time, unit="ms")
    t = pd.read_csv(folder / "trades.csv")
    t["at"] = pd.to_datetime(t.time, unit="ms")
    if start:
        e, t = e[e["at"] >= start], t[t["at"] >= start]
    if end:
        e, t = e[e["at"] < end], t[t["at"] < end]
    # Ocenění do pěti minut po půlnoci patří ještě předchozímu dni, denní obměna začíná až potom.
    day = (e["at"] - pd.Timedelta(minutes=2)).dt.floor("D")
    return e.groupby(day).equity.last(), t, e


def market(first, last, store):
    """Denní výnos průměru koše 60 měn. Den je označen svým začátkem."""
    import forward94 as f
    import neutral94 as v
    api = f.Archive(f.Store(store), pd.Timestamp(first))
    out = {}
    bot = json.loads((b.ROOT / "plan93.json").read_text(encoding="utf-8"))["hlavni"]
    for day in pd.date_range(first, min(pd.Timestamp(last), api.end - pd.Timedelta(days=1))):
        api.clock = f.ms(day) + 180_000
        p = b.panel(api, f.ms(day), api.contracts(), api.spot_bases())
        ok = p.universe(60, bot["age"], bot["floor"])[-1]
        names = [s for s, k in zip(p.symbols, ok) if k]
        i = [api.names.index(s) for s in names]
        h = api.h(f.ms(day))
        a, z = api.cube[h - 1, i, 3], pd.DataFrame(api.cube[h:h + 24, :, 3][:, i]).ffill().iloc[-1].to_numpy()
        out[day] = float(np.nanmean(z / a - 1))
    return pd.Series(out)


def capital(folder):
    """Počáteční kapitál účtu, starší stav ho nezapisoval."""
    return json.loads((Path(folder) / "state.json").read_text(encoding="utf-8")).get("capital", b.CAPITAL)


def judge(equity, trades, basket=None, raw=None, capital=b.CAPITAL):
    """Podmínky z plan94b.json. Vrací tabulku (podmínka, hodnota, splněno). Propad se počítá ze všech ocenění `raw`, ne jen z konců dne."""
    r = pd.concat([pd.Series([capital], [equity.index[0] - pd.Timedelta(days=1)]), equity]).pct_change().iloc[1:]
    curve = np.concatenate([[capital], equity.to_numpy()])
    path = curve if raw is None else np.concatenate([[capital], raw.equity.to_numpy()])
    fall = float((1 - path / np.maximum.accumulate(path)).max())
    weeks = pd.period_range(equity.index[0], equity.index[-1], freq="W")
    active = trades["at"].dt.to_period("W").nunique() / len(weeks)
    value = trades.value.abs()
    slip = float((trades.slip_bp * value).sum() / value.sum()) if len(trades) else np.nan
    rows = [("čistý výsledek", curve[-1] / capital - 1, curve[-1] > capital)]
    if basket is not None:
        x = pd.concat([r, basket], axis=1).dropna()
        if len(x) > 20:
            a = np.stack([np.ones(len(x)), x[1]], 1)
            k, *_ = np.linalg.lstsq(a, x[0], rcond=None)
            u = x[0] - a @ k
            se = np.sqrt(np.linalg.inv(a.T @ a)[0, 0] * (u @ u) / (len(x) - 2))
            rows += [("výsledek bez pohybu trhu ročně", k[0] * 365, k[0] > 0), ("  citlivost na trh", k[1], None), ("  t-statistika", k[0] / se, None)]
    rows += [("největší propad", fall, fall <= RULES["drawdown"]), ("týdny s obchody", active, active >= RULES["weeks"]), ("skluz v bazických bodech", slip, slip <= RULES["slip"])]
    return pd.DataFrame(rows, columns=["podminka", "hodnota", "splneno"]), r


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("box")
    a.add_argument("--against", help="druhý účet ke srovnání")
    a.add_argument("--start")
    a.add_argument("--end")
    a.add_argument("--zip", default=str(b.ROOT / "data" / "forward94" / "zip"))
    a.add_argument("--quick", action="store_true", help="bez stahování archivu, tedy bez očištění o trh")
    a = a.parse_args()
    equity, trades, raw = account(a.box, a.start, a.end)
    basket = None if a.quick else market(equity.index[0], equity.index[-1], a.zip)
    y, r = judge(equity, trades, basket, raw, capital(a.box))
    print(f"Účet {a.box}, {len(equity)} dní do {equity.index[-1]:%Y-%m-%d}, {len(trades)} obchodů")
    for k in y.itertuples():
        print(f"{k.podminka:34s} {k.hodnota:10.4f}  {'' if k.splneno is None else 'ANO' if k.splneno else 'NE'}")
    if len(equity) < 180:
        print("Méně než půl roku dat. Výsledek je jen průběžný, rozhoduje se 23. června a 23. prosince 2027.")
    if a.against:
        other = judge(*account(a.against, a.start, a.end)[:2], capital=capital(a.against))[1]
        q = pd.concat([r, other], axis=1).dropna()
        d = q.iloc[:, 0] - q.iloc[:, 1]
        print(f"Proti {a.against}: společných dní {len(d)}, rozdíl {d.sum():+.4f}, korelace {q.corr().iloc[0, 1]:.3f}, rozptyl rozdílu ročně {d.std() * 365 ** .5:.4f}")


if __name__ == "__main__":
    main()
