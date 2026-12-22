"""Verze 94 s většími pozicemi: přehrání účtu po hodinách. Signál se nemění, jen násobek vah."""
import numpy as np
import pandas as pd
import hourly91 as h
import replay93 as rp
import trend91 as t
import trend92 as r

if __name__ == "__main__":
    a = np.load(t.ROOT / "weights94.npz", allow_pickle=True)
    q, rows = r.Panel("full", keep=150), []
    for scale in (1.0, 1.5, 2.0, 3.0):
        big, act = rp.hourly(a["w"] * scale, list(a["names"]), q)
        for start, stop in (("2021-01-02", "2025-01-01"), ("2025-01-01", "2026-12-01")):
            for m in (r.MARKETS[0], rp.WIDE):
                e = r.simulate(q, big, act, h.Plan(band=rp.BAND), m, start, 10_000.0, rp.MINIMUM)[:stop]
                day = e.equity[e.index.hour == 0]
                month = day.resample("ME").last().pct_change().dropna()
                top = e.equity.cummax()
                rows.append(dict(nasobek=scale, od=start[:4], skluz=m.slip, rocne=(e.equity.iloc[-1] / 1e4) ** (365.25 / ((e.index[-1] - e.index[0]).days)) - 1, propad=(1 - e.equity / top).max(),
                                 den=day.pct_change().min(), mesic=month.min(), ztratovych=(month < 0).mean(), nejvyssi_expozice=e.gross.max(), dni_pod_vodou=int((e.equity < top).groupby((e.equity == top).cumsum()).sum().max() / 24)))
    print(pd.DataFrame(rows).round(3).to_string(index=False))
