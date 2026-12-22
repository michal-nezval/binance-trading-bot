import unittest
from importlib.util import find_spec
from types import SimpleNamespace
import numpy as np
import pandas as pd

if not all(map(find_spec, ("numba", "requests", "lightgbm"))):
    raise unittest.SkipTest("Potřebuje knihovny z requirements94.txt")
import nove99 as n

DAY = 86_400_000
NOW = 20_000 * DAY


def tables(young=("NEW",), price=1.0):
    """Tabulky bota se 60 staršími mincemi a novými kontrakty."""
    names = [f"C{i}" for i in range(60)] + list(young)
    close = 100 * np.exp(np.cumsum(np.random.default_rng(0).normal(0, .03, (200, len(names))), 0))
    close[:-10, 60:], close[-10:, 60:] = np.nan, price          # krátká historie, citlivost na trh je zatím 1
    ok = np.zeros((200, len(names)), bool)
    ok[:, :60] = True
    return SimpleNamespace(symbols=names, close=close, crypto=np.ones_like(ok), d=dict(fresh=np.ones_like(ok)), universe=lambda *a: ok)


class YoungTest(unittest.TestCase):
    def step(self, p, age, state, price=1.0, turnover=6e6, day=NOW):
        born = {s: day - (300 if s.startswith("C") else age) * DAY for s in p.symbols}
        return n.young(p, day, born, {s: turnover for s in p.symbols}, {s: price for s in p.symbols}, state)

    def test_enters_on_third_day_and_leaves_on_day_45(self):
        for age, held in ((2, False), (3, True), (44, True), (45, False)):
            self.assertEqual(self.step(tables(), age, {})[60] < 0, held, age)
        state = {}
        self.step(tables(), 10, state)
        self.assertEqual(self.step(tables(), 45, state)[60], 0)
        self.assertEqual(state["held"], {})

    def test_partial_first_day_does_not_count(self):
        p = tables()
        born = {s: NOW - 300 * DAY for s in p.symbols} | {"NEW": NOW - 3 * DAY + 1}      # začal chvíli po půlnoci
        w = n.young(p, NOW, born, {"NEW": 1e8}, {"NEW": 1.0}, {})
        self.assertEqual(w[60], 0)

    def test_hedge_and_limits(self):
        w = self.step(tables(), 10, {})
        self.assertAlmostEqual(w[60], -n.CAP)
        self.assertTrue((w[:60] > 0).all())
        w = self.step(tables([f"N{i}" for i in range(40)]), 10, {})
        self.assertLessEqual(np.abs(w).sum(), n.GROSS + 1e-9)

    def test_doubled_price_closes_for_good(self):
        state = {}
        self.step(tables(), 10, state, 1.0)
        self.assertEqual(state["held"], {"NEW": 1.0})
        self.assertEqual(self.step(tables(price=2.0), 11, state, 2.0)[60], 0)
        self.assertEqual(self.step(tables(price=1.0), 12, state, 1.0)[60], 0)       # po zavření se nevrací

    def test_small_turnover_or_missing_spot_is_skipped(self):
        self.assertEqual(self.step(tables(), 10, {}, turnover=4e6)[60], 0)
        p = tables()
        p.crypto[-1, 60] = False
        self.assertEqual(self.step(p, 10, {})[60], 0)

    def test_together_never_exceeds_full_exposure(self):
        base, new = np.array([[.5, -.5, 0.0]]), np.array([[.1, 0.0, -.2]])
        w = n.together(base, dict(w=new))
        self.assertLessEqual(np.abs(w).sum(), 1 + 1e-9)
        self.assertAlmostEqual(w[0, 2], -.2 * n.SHARE)


if __name__ == "__main__":
    unittest.main()
