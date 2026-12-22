"""Spustí živého bota den po dni nad archivem a porovná váhy i zůstatek s výzkumným výpočtem. Přepínače --93 a --97 volí verzi."""
import shutil, sys, tempfile
from pathlib import Path
import numpy as np
import pandas as pd
import bot94 as b
import hourly91 as h
import replay93 as rp
import trend91 as t
import trend92 as r
from archive_api94 import Archive

if __name__ == "__main__":
    start, stop = "2026-10-10", "2026-11-20"
    version = next((k for k in ("93", "97") if "--" + k in sys.argv), "94")
    a = np.load({"93": t.ROOT / "weights93c.npz", "94": t.ROOT / "weights94.npz", "97": t.ROOT.parent / "lab95" / "weights97.npz"}[version], allow_pickle=True)
    w, names = a["w"], list(a["names"])
    index = b.pd.Timestamp("2017-08-17") + pd.to_timedelta(np.arange(len(w)) + 1, "D")
    box = Path(tempfile.mkdtemp())
    api = Archive()
    bot = b.Bot(api, box / "data", box / "report", version)
    near, line = [], []
    for day in pd.date_range(start, stop):
        ms = int(day.tz_localize("UTC").timestamp() * 1000)
        for hour in (0, 8, 16):
            api.clock = ms + hour * b.HOUR + 180_000
            s = bot.step()
            if hour == 0:
                line.append(s["equity"])
        got = b.json.loads((box / "data" / "decisions" / f"{day:%Y-%m-%d}.json").read_text())["weights"]
        want = {a + "USDT": v for a, v in zip(names, w[index.get_loc(day)]) if abs(v) > 1e-9}
        keys = sorted(set(got) | set(want))
        g, v = (np.array([x.get(k, 0) for k in keys]) for x in (got, want))
        near.append((np.corrcoef(g, v)[0, 1], np.abs(g - v).sum() / 2))
    near = np.array(near)
    print("dní", len(near), "| korelace vah s výzkumem: průměr", near[:, 0].mean().round(4), "nejhorší", near[:, 0].min().round(4), "| rozdílná část portfolia", near[:, 1].mean().round(4))
    q = r.Panel("full", keep=150)
    big, act = rp.hourly(w, names, q)
    e = r.simulate(q, big, act, h.Plan(band=rp.BAND), r.MARKETS[0], start, 10_000.0, rp.MINIMUM)[:pd.Timestamp(stop) + pd.Timedelta(hours=16)]
    print("bot", round(s["equity"], 2), "výzkum", round(e.equity.iloc[-1], 2), "| obchodů", s["trades"], int(e.trades.sum()), "| financování", round(s["funding"], 2), round(e.funding.sum(), 2),
          "| poplatky a skluz", round(s["fees"] + s["slippage"], 2), round(e.cost.sum(), 2))
    d = e.equity[e.index.hour == 0].pct_change().to_numpy()[1:]
    print("korelace denních výnosů", np.corrcoef(d, np.diff(line)[:len(d)] / np.array(line)[:-1][:len(d)])[0, 1].round(4))
    print((box / "report" / "stav.md").read_text()[:900])
    shutil.rmtree(box)
