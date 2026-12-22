import json, tempfile, unittest
from pathlib import Path
import numpy as np
import bot93 as b

START = 1_790_000_000_000 // b.DAY * b.DAY


class Fake:
    """Malá burza s 60 kontrakty. Akcie TSLA nemá spotový pár a nesmí se obchodovat."""

    def __init__(self, n=60, seed=1):
        rng = np.random.default_rng(seed)
        self.bases = ["BTC", "ETH", "1000PEPE", "TSLA"] + [f"C{i}" for i in range(n - 4)]
        self.t0 = START - 260 * b.DAY
        self.path = 100 * np.exp(np.cumsum(rng.normal(0, .04, (330, n)), 0))
        self.rates = rng.normal(.0001, .0002, n)
        self.clock, self.gone, self.fail, self.thin = START + 180_000, set(), False, None

    def i(self, a):
        return self.bases.index(a[:-4])

    def now(self):
        return self.clock

    def contracts(self):
        return {a + "USDT": dict(base=a, onboard=self.t0, step=.001, minimum=5.) for a in self.bases if a + "USDT" not in self.gone}

    def spot_bases(self):
        return {"PEPE" if a == "1000PEPE" else a for a in self.bases if a != "TSLA"}

    def turnover(self):
        return {a + "USDT": 1e8 for a in self.bases}

    def days(self, a, end):
        k = (end - self.t0) // b.DAY
        return [(self.t0 + d * b.DAY, self.path[d, self.i(a)] * 1.01, self.path[d, self.i(a)], 1e8 + self.i(a)) for d in range(k - 200, k)]

    def funding(self, a, start, end):
        first = -(-start // (8 * b.HOUR)) * 8 * b.HOUR
        return [(at, self.rates[self.i(a)], self.price(a, at)) for at in range(first, end + 1, 8 * b.HOUR)]

    def price(self, a, at):
        return self.path[(at - self.t0) // b.DAY - 1, self.i(a)]

    def marks(self):
        return {a + "USDT": self.price(a + "USDT", self.clock) for a in self.bases if a + "USDT" not in self.gone}

    def book(self, a):
        if self.fail:
            raise OSError("výpadek")
        p, size = self.price(a, self.clock), self.thin or 1e9
        return [(p * .9995, size)], [(p * 1.0005, size)]


class BotTest(unittest.TestCase):
    def setUp(self):
        self.box = tempfile.TemporaryDirectory()
        self.api = Fake()
        self.bot = self.make()

    def tearDown(self):
        self.box.cleanup()

    def make(self):
        return b.Bot(self.api, Path(self.box.name) / "data", Path(self.box.name) / "report")

    def rows(self, name):
        return b.pd.read_csv(Path(self.box.name) / "data" / name)

    def test_first_day_opens_neutral_portfolio_without_stocks(self):
        s = self.bot.step()
        value = {a: q * s["marks"][a] for a, q in s["units"].items()}
        self.assertGreater(len(value), 30)
        self.assertNotIn("TSLAUSDT", value)
        self.assertLess(abs(sum(value.values())), .1 * b.CAPITAL)
        self.assertLessEqual(sum(map(abs, value.values())), 1.01 * b.CAPITAL)
        self.assertLessEqual(max(map(abs, value.values())), .051 * b.CAPITAL)
        self.assertLess(s["equity"], b.CAPITAL)            # zaplacené náklady

    def test_same_day_trades_once_and_state_survives_restart(self):
        n = self.bot.step()["trades"]
        self.api.clock += 3 * b.HOUR
        self.bot = self.make()
        s = self.bot.step()
        self.assertEqual(s["trades"], n)
        self.api.clock += b.DAY
        self.assertGreater(self.bot.step()["trades"], n)

    def test_books_balance(self):
        for _ in range(5):
            s = self.bot.step()
            self.api.clock += b.DAY // 2
        t, f = self.rows("trades.csv"), self.rows("funding.csv")
        flow = np.where(t.side == "nákup", -t.qty * t.price, t.qty * t.price).sum()
        self.assertAlmostEqual(s["cash"], b.CAPITAL + flow - (t.qty * t.price * b.FEE).sum() + f.amount.sum(), places=3)
        self.assertAlmostEqual(s["funding"], f.amount.sum(), places=4)
        units = {a: (np.where(g.side == "nákup", 1, -1) * g.qty).sum() for a, g in t.groupby("symbol")}
        for a, q in s["units"].items():
            self.assertAlmostEqual(units[a], q, places=6)

    def test_missed_funding_is_collected_once(self):
        self.bot.step()
        self.api.clock += b.DAY - b.HOUR
        self.bot.step()
        f = self.rows("funding.csv")
        self.assertEqual(f.groupby("symbol").size().unique().tolist(), [2])        # 8:00 a 16:00
        self.bot.step()
        self.assertEqual(len(self.rows("funding.csv")), len(f))

    def test_failure_leaves_no_partial_records(self):
        self.api.fail = True
        with self.assertRaises(OSError):
            self.bot.step()
        self.assertFalse((Path(self.box.name) / "data" / "state.json").exists())
        self.assertFalse((Path(self.box.name) / "data" / "trades.csv").exists())
        self.api.fail = False
        self.bot = self.make()
        self.assertGreater(self.bot.step()["trades"], 0)

    def test_delisted_contract_is_settled(self):
        s = self.bot.step()
        a = next(iter(s["units"]))
        self.api.gone.add(a)
        self.api.clock += b.DAY
        s = self.bot.step()
        self.assertNotIn(a, s["units"])
        self.assertIn("zrušený kontrakt", set(self.rows("trades.csv").reason))

    def test_drawdown_stop_closes_everything(self):
        s = self.bot.step()
        s["cash"] -= 2500
        self.api.clock += b.HOUR
        s = self.bot.step()
        self.assertTrue(s["halted"])
        self.assertEqual(s["units"], {})
        self.api.clock += b.DAY
        self.assertEqual(self.bot.step()["units"], {})

    def test_stop_keeps_closing_when_book_was_thin(self):
        s = self.bot.step()
        s["cash"] -= 2500
        self.api.clock += b.HOUR
        self.api.thin = .01
        s = self.bot.step()
        self.assertTrue(s["halted"] and s["units"])
        self.api.thin = None
        self.api.clock += b.HOUR
        self.assertEqual(self.bot.step()["units"], {})

    def test_thin_book_fills_partially(self):
        self.api.thin = .01
        s = self.bot.step()
        self.assertLess(sum(abs(q) * s["marks"][a] for a, q in s["units"].items()), .1 * b.CAPITAL)

    def test_invalid_price_never_reaches_saved_state(self):
        self.bot.step()
        before = (Path(self.box.name) / "data" / "state.json").read_text()
        a = next(iter(self.bot.s["units"]))
        real = self.api.marks
        self.api.marks = lambda: real() | {a: float("nan")}
        self.api.clock += b.HOUR
        with self.assertRaises(ValueError):
            self.bot.step()
        self.assertEqual((Path(self.box.name) / "data" / "state.json").read_text(), before)

    def test_blocked_location_is_reported_without_retries(self):
        calls = []
        api = b.Binance()
        api.http = type("H", (), {"get": lambda self, *a, **k: calls.append(1) or type("R", (), {"status_code": 451})()})()
        with self.assertRaisesRegex(RuntimeError, "451"):
            api.now()
        self.assertEqual(len(calls), 1)

    def test_sweep_walks_levels(self):
        self.assertEqual(b.sweep([(10., 1.), (11., 1.)], 1.5), (1.5, (10 + 5.5) / 1.5))
        self.assertEqual(b.sweep([(10., 1.)], 5.)[0], 1.)

    def test_model_hash_guards(self):
        meta, m = b.models()
        self.assertEqual(len(m), len(meta["files"]))
        self.assertEqual(m[0].num_feature(), len(meta["features"]) + meta["context"])


if __name__ == "__main__":
    unittest.main()
