"""Falešná burza nad místním archivem. Bot 94 se přes ni zkouší se stejným kódem jako naživo."""
import json
import numpy as np
import pandas as pd
import trend91 as t
from bot94 import DAY, HOUR

T0 = int(t.START.tz_localize("UTC").timestamp() * 1000)


class Archive:
    def __init__(self, slip=.0005):
        self.names, self.cube = t.load("PERP", "full")
        self.rate = np.load(t.ROOT / "RATE-full.npy", mmap_mode="r")
        self.spots = {}
        for q in ("USDT", "USDC"):
            names, cube = t.load(q, "full")
            for j, a in enumerate(names):
                self.spots.setdefault(a, []).append((cube, j))
        self.slip, self.clock = slip, None
        self.first = {}

    def window(self, a, start, end):
        i, k = (start - T0) // HOUR, (end - T0) // HOUR
        return np.asarray(self.cube[max(i, 0):k, self.names.index(a)]).astype(float)

    def name(self, symbol):
        return symbol[:-4]

    def now(self):
        return self.clock

    def contracts(self):
        h = (self.clock - T0) // HOUR
        live = ~np.isnan(np.asarray(self.cube[h - 24:h, :, t.C])).all(0)
        out = {}
        for j in np.flatnonzero(live):
            a = self.names[j]
            if a not in self.first:
                self.first[a] = int(np.argmax(~np.isnan(np.asarray(self.cube[:, j, t.C]))))
            out[a + "USDT"] = dict(base=a, onboard=T0 + self.first[a] * HOUR, step=1e-9, minimum=5.0)
        return out

    def spot_bases(self):
        h = (self.clock - T0) // HOUR
        return {a for a, v in self.spots.items() if any((~np.isnan(np.asarray(c[h - 24:h, j, t.C]))).any() for c, j in v)}

    def turnover(self):
        h = (self.clock - T0) // HOUR
        q = np.nansum(np.asarray(self.cube[h - 24:h, :, t.Q]).astype(float), 0)
        return {a + "USDT": v for a, v in zip(self.names, q)}

    def days(self, symbol, end):
        n = 200
        x = self.window(self.name(symbol), end - n * DAY, end).reshape(n, 24, 6)
        out = []
        for i, d in enumerate(x):
            if not np.isnan(d[:, t.C]).all():
                out.append((end - (n - i) * DAY, float(np.nanmax(d[:, t.H])), float(d[~np.isnan(d[:, t.C]), t.C][-1]), float(np.nansum(d[:, t.Q]))))
        return out

    def funding(self, symbol, start, end):
        j = self.names.index(self.name(symbol))
        i, k = -((T0 - start) // HOUR), (end - T0) // HOUR + 1
        r = np.asarray(self.rate[i:k, j])
        return [(T0 + (i + int(m)) * HOUR, float(r[m]), float(self.cube[i + int(m) - 1, j, t.C])) for m in np.flatnonzero(np.isfinite(r))]

    def marks(self):
        h = (self.clock - T0) // HOUR
        x = np.asarray(self.cube[h - 1, :, t.C])
        return {a + "USDT": float(v) for a, v in zip(self.names, x) if v > 0}

    def book(self, symbol):
        h = (self.clock - T0) // HOUR
        x = self.cube[h, self.names.index(self.name(symbol))].astype(float)
        p = x[t.Q] / x[t.BASE]
        return [(p * (1 - self.slip), 1e18)], [(p * (1 + self.slip), 1e18)]
