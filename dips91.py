"""Studie: vracejí se ceny po prudkém společném propadu? Pouze vývojové období."""
import warnings
import numpy as np
import pandas as pd
import trend91 as t

warnings.simplefilter("ignore")


def table(cube, names, count=30):
    d = t.daily(cube)
    age = t.ages(d["close"], 3)
    member, sigma, _ = t.universe(d, age, t.Rules(count=count))
    use = np.flatnonzero(member.any(0))
    member, sigma = member[:, use], sigma[:, use]
    close = pd.DataFrame(np.asarray(cube[:, use, t.C], dtype=float)).ffill(limit=3).to_numpy()
    vwap = (cube[:, use, t.Q].astype(float) / cube[:, use, t.BASE])
    n = len(member) * 24
    return close[:n], vwap[:n], np.repeat(member, 24, 0), np.repeat(sigma, 24, 0), np.array(names)[use]


def study(close, vwap, member, sigma, back, k, hold, market=True):
    n = len(close)
    m, s = np.zeros_like(member), np.full_like(sigma, np.nan)
    m[24:], s[24:] = member[:-24], sigma[:-24]           # denní veličiny známé z předchozího dne
    move = np.full_like(close, np.nan)
    move[back:] = np.log(close[back:] / close[:-back])
    z = move / (s * np.sqrt(back / 24 / 365))
    z = np.where(m, z, np.nan)
    signal = np.nanmedian(z, 1) if market else None
    hit = (signal[:, None] < -k) & m if market else (z < -k) & m
    entry = np.full_like(close, np.nan)
    entry[:-1] = vwap[1:]
    leave = np.full_like(close, np.nan)
    leave[:-1 - hold] = vwap[1 + hold:]
    gain = leave / entry - 1
    # první výskyt, potom pauza po dobu držení
    last = np.full(close.shape[1], -10**9)
    rows = []
    for i in np.flatnonzero(hit.any(1)):
        for j in np.flatnonzero(hit[i] & (i - last > hold)):
            if np.isfinite(gain[i, j]):
                rows.append((i, j, gain[i, j] - .003))
                last[j] = i
    x = pd.DataFrame(rows, columns=["hour", "asset", "net"])
    x["time"] = t.START + pd.to_timedelta(x.hour + 1, "h")
    return x


if __name__ == "__main__":
    names, cube = t.load("USDT", "dev")
    parts = table(cube, names)
    rows = []
    for market in (True, False):
        for back in (4, 24, 72):
            for k in (2, 3):
                for hold in (4, 24, 72):
                    x = study(*parts[:4], back, k, hold, market)
                    x = x[x.time >= "2019"]
                    day = x.groupby(x.time.dt.date).net.mean()
                    year = x.groupby(x.time.dt.year).net.mean().mul(100).round(2).rename(index=str).to_dict()
                    rows.append(dict(trh=market, okno=back, k=k, drzeni=hold, n=len(x), dny=len(day), prumer=day.mean() * 100,
                                     t=day.mean() / day.std() * len(day) ** .5 if len(day) > 2 else 0, **year))
    pd.set_option("display.width", 220)
    print(pd.DataFrame(rows).round(2).to_string(index=False))
