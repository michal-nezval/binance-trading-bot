import json, tempfile, unittest
from importlib.util import find_spec
from pathlib import Path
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
    bars = {hour - k * b.HOUR: (2.0 + k / 100, 2.0 + k / 100) for k in range(0, 30) if k != 1}       # v poslední ukončené hodině se neobchodovalo
    rates = [(hour - 8 * b.HOUR, .0003), (hour - 4 * b.HOUR, -.0001), (hour, .0002)]
    a.__dict__.update(a=archive, t0=T0, at={"KRAUSDT": 0, "SPIUSDT": 1}, jobs={}, lot={}, ends={}, bot=None, where={}, file=None, seen={},
                      open=np.column_stack([np.ones(61, bool), np.arange(61) % 4 == 0]), last=np.full((61 * 24 + 4, 2), 2.0),
                      okx={s: o.coin(bars, rates, 10.0, .002, T0) for s in ("OKXUSDT", "SPIUSDT", "KRAUSDT", "JINAUSDT")})
    a.okx["NOVAUSDT"] = o.coin(bars, rates, 10.0, .002, NOW + b.DAY)
    a.okx["TICHAUSDT"] = o.coin({hour - 80 * b.HOUR: (2.0, 2.0)}, rates, 10.0, .002, T0)             # tři dny bez obchodu
    return a


class BothTest(unittest.TestCase):
    def setUp(self):
        self.a = both({"OKXUSDT": 2.03, "SPIUSDT": 2.0, "KRAUSDT": 2.0, "JINAUSDT": 9.0, "NOVAUSDT": 2.0, "TICHAUSDT": 2.5})

    def test_coin_goes_to_okx_only_when_kraken_sleeps(self):
        there = {s: self.a.there(s) for s in self.a.okx}
        self.assertEqual(there, {"OKXUSDT": True, "SPIUSDT": True, "KRAUSDT": False, "JINAUSDT": False, "NOVAUSDT": False, "TICHAUSDT": False})    # živý Kraken, jiná cena, čerstvě uvedená, bez obchodů

    def test_held_coin_keeps_its_exchange(self):
        with tempfile.TemporaryDirectory() as box:
            bot = SimpleNamespace(data=Path(box), s=dict(units={"SPIUSDT": 5.0}))
            (Path(box) / "burzy.json").write_text(json.dumps({"SPIUSDT": "Kraken"}), encoding="utf-8")
            self.a.bind(bot)
            self.assertFalse(self.a.there("SPIUSDT"))           # pravidlo ji posílá na OKX, ale pozice vznikla na Krakenu
            bot.s["units"] = {}
            self.a.a.clock += b.DAY                             # další den už držená není a rozhoduje pravidlo
            self.assertTrue(self.a.there("SPIUSDT"))
            self.assertEqual(json.loads((Path(box) / "burzy.json").read_text()), {"SPIUSDT": "OKX"})
            bot.s["units"] = {"SPIUSDT": -3.0}
            self.a.open[:] = True                               # Kraken ožil, pozice z OKX tam zdarma nepřeskočí
            self.a.a.clock += b.DAY
            self.assertTrue(self.a.there("SPIUSDT"))
            (Path(box) / "burzy.json").write_text("{", encoding="utf-8")
            self.a.bind(bot)                                    # poškozený soubor účet nezastaví
            self.assertEqual(self.a.where, {})

    def test_decision_holds_for_the_whole_day(self):
        self.assertTrue(self.a.there("SPIUSDT"))
        self.a.open[:] = True
        self.a.a.clock += 5 * b.HOUR
        self.assertTrue(self.a.there("SPIUSDT"))
        self.a.a.clock += b.DAY
        self.assertFalse(self.a.there("SPIUSDT"))

    def test_prices_know_only_finished_hours(self):
        self.assertEqual(self.a.close("OKXUSDT"), 2.02)                     # hodina před poslední, právě běžící se nepoužije
        self.assertEqual(self.a.marks()["OKXUSDT"], 2.02)
        self.assertEqual(self.a.contracts()["OKXUSDT"], dict(step=10.0, minimum=20.2))
        bids, asks = self.a.book("OKXUSDT")
        np.testing.assert_allclose((bids[0][0], asks[0][0]), (2.0 * .998, 2.0 * 1.002))
        self.a.a.clock += b.HOUR                                            # hodina, ve které se neobchodovalo
        with self.assertRaises(OSError):
            self.a.book("OKXUSDT")

    def test_dead_market_is_settled_with_a_penalty(self):
        self.a.seen["TICHAUSDT"] = self.a.clock // b.DAY, True              # pozice tam zůstala z dřívějška
        self.assertEqual(self.a.marks()["TICHAUSDT"], 2.5)                  # tři dny stará cena se k ocenění nepoužije, platí cena Binance
        bids, asks = self.a.book("TICHAUSDT")
        np.testing.assert_allclose((bids[0][0], asks[0][0]), (2.0 * .98, 2.0 * 1.02))

    def test_funding_and_spread(self):
        hour = NOW // b.HOUR * b.HOUR
        rows = self.a.paid("OKXUSDT", hour - 5 * b.HOUR, NOW)
        self.assertEqual([(t, r) for t, r, _ in rows], [(hour - 4 * b.HOUR, -.0001), (hour, .0002)])
        self.assertEqual(rows[0][2], 2.05)
        self.assertEqual(self.a.half("OKXUSDT"), .002)


if __name__ == "__main__":
    unittest.main()
