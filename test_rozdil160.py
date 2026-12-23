import unittest
from importlib.util import find_spec

if not all(map(find_spec, ("pandas", "requests"))):
    raise unittest.SkipTest("Potřebuje knihovny z requirements94.txt")
import numpy as np
import pandas as pd
import rozdil160 as r

DAYS = pd.date_range("2026-11-20", "2026-12-31")            # 23. 12. je středa, 28. 12. pondělí


def table(okx, kraken, usd=5e6, drift=0.0):
    n = len(DAYS)
    return pd.DataFrame(dict(kraken=kraken / 365, okx=okx / 365, pk=100.0 * (1 + drift) ** np.arange(n), po=100.0, usd=usd), DAYS)


def fresh():
    return dict(start="2026-12-23", day=None, equity=r.CAPITAL, peak=r.CAPITAL, held=[], edge={}, funding=0.0, basis=0.0, costs=0.0, trades=0, rows=[])


class RuleTest(unittest.TestCase):
    def test_choose_keeps_good_pairs_and_fills_the_rest(self):
        edge = dict(A=.30, B=.20, C=.10, D=.06, E=.055, F=.04, G=.03, H=.01)
        self.assertEqual(r.choose([], edge, list(edge)), ["A", "B", "C", "D", "E"])
        self.assertEqual(r.choose(["G", "H"], edge, list(edge)), ["G", "A", "B", "C", "D"])        # G zůstává nad 2 %, H ne
        self.assertEqual(r.choose(["A"], edge, ["B", "C"]), ["B", "C"])                             # s A už se obchodovat nedá
        self.assertEqual(r.choose([], dict(A=.04, B=np.nan), ["A", "B"]), [])

    def test_account_collects_the_difference_and_pays_costs_once(self):
        tables = dict(A=table(.11, -.07), B=table(.11, .09), C=table(.05, -.03, usd=1e5))          # B má malý rozdíl, C malý obrat
        cost = dict(A=.002, B=.002, C=.002)
        s = r.advance(fresh(), tables, cost, pd.Timestamp("2026-12-25"))
        self.assertEqual((s["held"], s["day"], s["trades"]), (["A"], "2026-12-24", 2))
        self.assertAlmostEqual(s["costs"], 100 * .2 * .002, 6)
        self.assertAlmostEqual(s["funding"], 2 * 100 * .2 * .18 / 365, 3)
        self.assertAlmostEqual(s["equity"], 100 + s["funding"] + s["basis"] - s["costs"], 6)
        again = r.advance(dict(s), tables, cost, pd.Timestamp("2026-12-25"))
        self.assertEqual(len(again["rows"]), 2)                                                     # opakované spuštění nic nepřičte
        s = r.advance(s, tables, cost, pd.Timestamp("2026-12-31"))
        self.assertEqual((s["day"], s["trades"], s["held"]), ("2026-12-30", 2, ["A"]))             # pondělní rozhodnutí pár nechá
        self.assertIn("| A | 18,0 % |", r.report(s))

    def test_price_gap_between_exchanges_is_counted(self):
        s = r.advance(fresh(), dict(A=table(.11, -.07, drift=.01)), dict(A=.002), pd.Timestamp("2026-12-24"))
        self.assertAlmostEqual(s["basis"], 100 * .2 * .01, 4)                                       # Kraken zdražil o 1 %, dlouhá strana je tam

    def test_pair_without_enough_history_waits(self):
        short = table(.11, -.07)
        short.loc[short.index < "2026-12-18", ["okx", "kraken"]] = np.nan
        s = r.advance(fresh(), dict(A=short), dict(A=.002), pd.Timestamp("2026-12-25"))
        self.assertEqual((s["held"], s["equity"]), ([], 100.0))


if __name__ == "__main__":
    unittest.main()
