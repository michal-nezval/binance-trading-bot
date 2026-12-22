import unittest
from dataclasses import replace
from importlib.util import find_spec
import numpy as np
import pandas as pd

if not all(map(find_spec, ("numba", "requests", "lightgbm"))):
    raise unittest.SkipTest("Potřebuje knihovny z requirements94.txt")
import carry92 as c
import trend91 as t


class Fake(c.Data):
    def __init__(self, rate=.0003, days=200, assets=3, vol=.01, seed=0, basis=0.0):
        rng = np.random.default_rng(seed)
        n = days * 24
        p = 100 * np.exp(np.cumsum(rng.normal(0, vol, (n, assets)), 0))
        cube = np.stack([p, p, p, p, np.full_like(p, 1e6), 1e6 * p], -1)
        self.spot, self.perp = cube.astype("f4"), (cube * np.array([1 + basis] * 4 + [1, 1 + basis])).astype("f4")
        self.rate = np.full((n, assets), np.nan)
        self.rate[::8] = rate
        self.names, self.hours = [f"A{i}" for i in range(assets)], n


START = "2017-10-20"
RULES = replace(c.Rules(), slots=3, gross=.6)


class Carry(unittest.TestCase):
    def test_price_moves_cancel_and_funding_is_collected(self):
        d = Fake()
        x, log = c.simulate(d, RULES, start=START, cache={})
        self.assertEqual(len(log[log.side > 0]), 3)
        gain = x.equity.iloc[-1] / 10_000 - 1
        self.assertAlmostEqual(gain, (x.funding.sum() - x.cost.sum()) / 10_000, delta=1e-4)
        # 0,03 % za 8 h na zhruba 60 % účtu
        self.assertGreater(x.funding.sum(), 0)

    def test_negative_rate_never_enters(self):
        x, log = c.simulate(Fake(rate=-.0003), RULES, start=START, cache={})
        self.assertEqual(len(log), 0)
        self.assertEqual(x.equity.iloc[-1], 10_000)

    def test_exit_when_rate_drops_and_short_pays_negative(self):
        d = Fake(vol=.002)
        d.rate[100 * 24::8] = -.0003
        x, log = c.simulate(d, RULES, start=START, cache={})
        self.assertEqual(len(log[log.side < 0]), 3)
        self.assertLess(x.funding.min(), 0)
        self.assertEqual(x.used.iloc[-1], 0)

    def test_no_lookahead(self):
        a, b = Fake(), Fake()
        k = 150 * 24
        b.rate[k:] = -.01
        b.spot[k:] *= 2
        b.perp[k:] *= 2
        x, _ = c.simulate(a, RULES, start=START, cache={})
        y, _ = c.simulate(b, RULES, start=START, cache={})
        at = t.START + pd.Timedelta(hours=k - 1)
        pd.testing.assert_series_equal(x.equity[:at], y.equity[:at])

    def test_margin_guard_trims(self):
        d = Fake(vol=0)
        up = np.linspace(1, 6, d.hours)[:, None]
        d.spot[..., :4] *= up[..., None]
        d.perp[..., :4] *= up[..., None]
        d.spot[..., 5] *= up
        d.perp[..., 5] *= up
        x, log = c.simulate(d, RULES, start=START, cache={})
        self.assertLess(x.used.max(), .80)
        self.assertGreater(len(log[log.side < 0]), 0)

    def test_costs(self):
        d = Fake(rate=.0003, vol=0)
        x, log = c.simulate(d, replace(RULES, slots=1), start=START, cache={})
        first = log.iloc[0]
        self.assertAlmostEqual(first.cost / (first.units * first.spot), .0015 + .0010, places=6)


if __name__ == "__main__":
    unittest.main()
