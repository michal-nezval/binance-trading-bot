import unittest
from importlib.util import find_spec
from types import SimpleNamespace
import numpy as np

if not all(map(find_spec, ("numba", "requests", "lightgbm"))):
    raise unittest.SkipTest("Potřebuje knihovny z requirements94.txt")
import bot94 as b
import eu157 as o

T0 = 460_000 * b.HOUR // b.DAY * b.DAY
NOW = T0 + 60 * b.DAY + 3 * b.HOUR + 180_000


def both(marks):
    a = o.Both.__new__(o.Both)
    archive = SimpleNamespace(clock=NOW, marks=lambda: dict(marks), contracts=lambda: {s: dict(step=1.0, minimum=5.0) for s in marks})
    hour = NOW // b.HOUR * b.HOUR
    bars = {hour - k * b.HOUR: (2.0 + k / 100, 2.0 + k / 100) for k in range(0, 30) if k != 1}       # poslední ukončená hodina chybí
    a.__dict__.update(a=archive, t0=T0, at={"KRAUSDT": 0, "SPIUSDT": 1}, jobs={}, lot={}, ends={},
                      open=np.column_stack([np.ones(61, bool), np.arange(61) % 4 == 0]), last=np.full((61 * 24 + 4, 2), 2.0),
                      okx={s: dict(bars=bars, rates=[(hour - 8 * b.HOUR, .0003), (hour - 4 * b.HOUR, -.0001), (hour, .0002)], lot=10.0, half=.002, since=T0) for s in ("OKXUSDT", "SPIUSDT", "KRAUSDT", "JINAUSDT")})
    a.okx["NOVAUSDT"] = dict(a.okx["OKXUSDT"], since=NOW + b.DAY)
    return a


class BothTest(unittest.TestCase):
    def setUp(self):
        self.a = both({"OKXUSDT": 2.03, "SPIUSDT": 2.0, "KRAUSDT": 2.0, "JINAUSDT": 9.0, "NOVAUSDT": 2.0})

    def test_coin_goes_to_okx_only_when_kraken_sleeps(self):
        there = {s: self.a.there(s) for s in self.a.okx}
        self.assertEqual(there, {"OKXUSDT": True, "SPIUSDT": True, "KRAUSDT": False, "JINAUSDT": False, "NOVAUSDT": False})    # živý Kraken, jiná cena, čerstvě uvedená

    def test_prices_know_only_finished_hours(self):
        self.assertEqual(self.a.close("OKXUSDT"), 2.02)                     # hodina před poslední, právě běžící se nepoužije
        self.assertEqual(self.a.marks()["OKXUSDT"], 2.02)
        self.assertEqual(self.a.contracts()["OKXUSDT"], dict(step=10.0, minimum=20.2))
        bids, asks = self.a.book("OKXUSDT")
        np.testing.assert_allclose((bids[0][0], asks[0][0]), (2.0 * .998, 2.0 * 1.002))
        self.a.a.clock += b.HOUR                                            # hodina, ve které se neobchodovalo
        with self.assertRaises(OSError):
            self.a.book("OKXUSDT")

    def test_funding_and_spread(self):
        hour = NOW // b.HOUR * b.HOUR
        rows = self.a.paid("OKXUSDT", hour - 5 * b.HOUR, NOW)
        self.assertEqual([(t, r) for t, r, _ in rows], [(hour - 4 * b.HOUR, -.0001), (hour, .0002)])
        self.assertEqual(rows[0][2], 2.05)
        self.assertEqual(self.a.half("OKXUSDT"), .002)


if __name__ == "__main__":
    unittest.main()
