import unittest
from importlib.util import find_spec
from types import SimpleNamespace
import numpy as np
import pandas as pd

if not all(map(find_spec, ("numba", "requests", "lightgbm"))):
    raise unittest.SkipTest("Potřebuje knihovny z requirements94.txt")
import bot94 as b
import eu105 as e

H = b.HOUR


def market(days=40, coins=2):
    """Kraken bez stahování: první mince se obchoduje pořád, druhá posledních pět dní ne."""
    k = e.Kraken.__new__(e.Kraken)
    n = days * 24
    k.a = SimpleNamespace(clock=0, marks=lambda: {"BTCUSDT": 5.0}, end="konec archivu")
    k.t0, k.mine = 0, ["AUSDT", "BUSDT"][:coins]
    k.at = {s: j for j, s in enumerate(k.mine)}
    k.bars = np.full((n, coins, 4), np.nan)
    k.bars[:, 0, :3] = 10.0, 11.0, 1e4
    k.bars[:-120, 1, :3] = 20.0, 21.0, 1e4
    k.rate = np.full((n, coins), .001)
    k.last = pd.DataFrame(k.bars[..., 1]).ffill().to_numpy()
    day = np.nan_to_num(k.bars[..., 2]).reshape(days, 24, coins).sum(1)
    k.median = pd.DataFrame(day).rolling(30).median().to_numpy()
    k.open = (np.nan_to_num(k.median) > e.FLOOR) & (day > 0)
    k.clock = 39 * b.DAY + 180_000
    k.ends, k.jobs = {}, {s: (f"PF_{s[0]}USD", 1) for s in k.mine}
    return k


class KrakenTest(unittest.TestCase):
    def test_contract_multiples(self):
        self.assertEqual([e.scale("1000PEPE", "PEPE"), e.scale("1MBABYDOGE", "BABYDOGE"), e.scale("SOL", "SOL")], [1e3, 1e6, 1.0])

    def test_only_traded_coins_are_allowed(self):
        a = market().allow(["AUSDT", "BUSDT", "CUSDT"], 39 * b.DAY, 5)
        self.assertEqual(a.sum(0).tolist(), [5, 1, 0])          # druhá mince naposledy pátý den od konce, třetí na Krakenu není

    def test_contract_with_announced_end_is_closed_three_days_before(self):
        k = market()
        k.ends = {"PF_AUSD": 41 * b.DAY + 10 * H}                                    # konec dopoledne, poslední povolené rozhodnutí tři dny předtím
        self.assertEqual(k.allow(["AUSDT"], 39 * b.DAY, 3)[:, 0].tolist(), [True, True, False])
        self.assertEqual(k.allow(["AUSDT"], 38 * b.DAY, 3)[:, 0].tolist(), [True, True, True])

    def test_list_of_announced_ends(self):
        x = e.ends()
        self.assertEqual(x["PF_RUNEUSD"], 1_798_624_800_000)
        self.assertTrue(all(s.startswith("PF_") and s.endswith("USD") for s in x))

    def test_book_uses_kraken_price_and_measured_slippage(self):
        k = market()
        bid, ask = (x[0][0] for x in k.book("AUSDT"))
        self.assertAlmostEqual((ask + bid) / 2, 10.0)
        self.assertAlmostEqual((ask / bid - 1) / 2 * 1e4, 1.5 * np.exp(e.BASE + e.SLOPE * np.log(24e4)), 1)

    def test_quiet_hour_is_retried_and_dead_coin_is_settled(self):
        k = market()
        k.bars[39 * 24, 0] = np.nan
        with self.assertRaises(OSError):
            k.book("AUSDT")
        self.assertAlmostEqual(k.book("BUSDT")[0][0][0], 21.0 * .98)

    def test_smallest_order_comes_from_kraken(self):
        k = market()
        k.lot = {"AUSDT": .5}
        k.a.contracts = lambda: {"AUSDT": dict(base="A", onboard=0, step=1e-9, minimum=5.0), "CUSDT": dict(base="C", onboard=0, step=1e-9, minimum=5.0)}
        c = k.contracts()
        self.assertEqual((c["AUSDT"]["step"], c["AUSDT"]["minimum"], c["AUSDT"]["base"]), (.5, 5.5, "A"))
        self.assertEqual(c["CUSDT"]["minimum"], 5.0)

    def test_coin_removed_from_kraken_does_not_freeze_the_account(self):
        k = market()
        k.a.marks = lambda: {"RUNEUSDT": 2.0}
        self.assertEqual(k.paid("RUNEUSDT", 0, 39 * b.DAY), [])
        self.assertAlmostEqual(k.book("RUNEUSDT")[0][0][0], 1.96)
        with self.assertRaises(OSError):
            k.book("NICUSDT")

    def test_funding_every_hour_and_marks(self):
        k = market()
        paid = k.paid("AUSDT", 39 * b.DAY - 3 * H + 1, 39 * b.DAY)
        self.assertEqual([p[0] for p in paid], [39 * b.DAY - 2 * H, 39 * b.DAY - H, 39 * b.DAY])
        self.assertEqual(paid[0][1:], (.001, 11.0))
        self.assertEqual(k.marks(), {"BTCUSDT": 5.0, "AUSDT": 11.0, "BUSDT": 21.0})

    def test_everything_else_comes_from_binance_archive(self):
        k = market()
        self.assertEqual(k.end, "konec archivu")
        k.clock = 7
        self.assertEqual(k.a.clock, 7)


if __name__ == "__main__":
    unittest.main()
