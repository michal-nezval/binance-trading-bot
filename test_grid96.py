import unittest
from importlib.util import find_spec
import numpy as np
import pandas as pd

if not all(map(find_spec, ("numba", "requests", "lightgbm"))):
    raise unittest.SkipTest("Potřebuje knihovny z requirements94.txt")
import cross93 as x
import grid96 as g
import lab95 as l

FREE = x.Market("free", 0.0, 0.0)


def grid(price, rate=None):
    a = g.Grid.__new__(g.Grid)
    a.fill, a.hours = np.asarray(price, float), len(price)
    paid = np.zeros_like(a.fill) if rate is None else np.asarray(rate, float)
    a.paid = np.cumsum(np.vstack([np.zeros((1, paid.shape[1])), paid]), 0)
    return a


class GridTest(unittest.TestCase):
    first = str(g.SINCE.date())

    def test_only_costs_when_prices_stand(self):
        a, w = grid(np.full((240, 2), 100.0)), np.full((40, 2), np.nan)
        w[0], w[4] = [.5, -.5], [-.5, .5]
        e = a.evaluate(w, x.NORMAL, 6, self.first)
        self.assertAlmostEqual(e.net.iloc[0], -.001)
        self.assertAlmostEqual(e.net.iloc[1], -.002)
        self.assertAlmostEqual(e.net.iloc[2:].abs().sum(), 0)

    def test_double_slippage_only_where_marked(self):
        w, heavy = np.full((40, 2), np.nan), np.zeros((40, 2), bool)
        w[0], heavy[:, 1] = [.5, -.5], True
        e = grid(np.full((240, 2), 100.0)).evaluate(w, x.NORMAL, 6, self.first, heavy)
        self.assertAlmostEqual(e.net.iloc[0], -.001 - .5 * .0005)

    def test_empty_row_keeps_units_not_weights(self):
        p = np.full((240, 1), 100.0)
        p[24:], p[48:] = 200.0, 400.0
        w = np.full((40, 1), np.nan)
        w[0] = .5
        e = a = grid(p).evaluate(w, FREE, 6, self.first)
        self.assertAlmostEqual(e.net.iloc[0], .5)               # 0,5 z účtu na dvojnásobku
        self.assertAlmostEqual(e.net.iloc[1], 1 / 1.5)          # podíl mezitím vzrostl na dvě třetiny
        self.assertAlmostEqual(a.turnover.iloc[1:].sum(), 0)

    def test_funding_is_paid_by_holder_at_that_hour(self):
        rate = np.zeros((240, 1))
        rate[6], rate[30] = .01, .02
        w = np.full((40, 1), np.nan)
        w[0], w[1], w[4] = 1.0, 0.0, -1.0                       # long do 6:00 včetně platby, short od dalšího dne
        e = grid(np.full((240, 1), 50.0), rate).evaluate(w, FREE, 6, self.first)
        self.assertAlmostEqual(e.net.iloc[0], -.01)
        self.assertAlmostEqual(e.net.iloc[1], .02)

    def test_future_prices_do_not_change_past(self):
        rng = np.random.default_rng(0)
        p, w = 100 * np.exp(np.cumsum(rng.normal(0, .01, (480, 3)), 0)), rng.normal(0, .2, (80, 3))
        q = p.copy()
        q[300:] *= rng.uniform(.5, 2, (180, 3))
        a, b = (grid(k).evaluate(w, x.NORMAL, 6, self.first).net for k in (p, q))
        np.testing.assert_allclose(a.iloc[:12], b.iloc[:12])
        self.assertGreater((a - b).abs().iloc[12:].sum(), 0)


class CompareTest(unittest.TestCase):
    def test_same_volatility_and_chance(self):
        at = pd.date_range("2021-01-01", periods=800)
        base = pd.Series(np.random.default_rng(1).normal(.001, .01, 800), at)
        same = l.compare(base * 3, base)                        # větší páka není zlepšení
        self.assertAlmostEqual(same["rozdil"], 0)
        better = l.compare(base + .001, base)
        self.assertAlmostEqual(better["rozdil"], .365, 6)
        self.assertEqual(better["nahoda"], 0)


if __name__ == "__main__":
    unittest.main()
