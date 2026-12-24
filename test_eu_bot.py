import json, tempfile, unittest
from importlib.util import find_spec
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
import numpy as np
import pandas as pd

if not all(map(find_spec, ("numba", "requests", "lightgbm"))):
    raise unittest.SkipTest("Potřebuje knihovny z requirements94.txt")
import bot94 as b
import eu_bot as u
import portfolio as p

HOUR = b.HOUR
NOW = 460_000 * HOUR + 900_000


def live():
    a = u.Live.__new__(u.Live)
    a.k = SimpleNamespace(jobs={"BTCUSDT": ("PF_XBTUSD", 1.0), "1000PEPEUSDT": ("PF_PEPEUSD", 1000.0)}, lot={"BTCUSDT": .0001, "1000PEPEUSDT": 1.0})
    a.at, a.quotes, a.rates = NOW, {}, {}
    return a


def answer(tickers=60, book=None, rates=()):
    rows = [dict(symbol="PF_XBTUSD", markPrice=40_000.0, relativeFundingRate=1e-5), dict(symbol="PF_PEPEUSD", markPrice=3e-6, relativeFundingRate=-2e-5)]
    rows += [dict(symbol=f"PF_C{i}USD", markPrice=1.0) for i in range(tickers - 2)]
    return lambda url, **q: dict(tickers=rows) if url.endswith("tickers") else dict(orderBook=book) if url.endswith("orderbook") else dict(rates=list(rates))


class LiveTest(unittest.TestCase):
    def test_prices_and_smallest_order_in_binance_units(self):
        a = live()
        with mock.patch.object(u.e, "ask", answer()), mock.patch.object(b.Binance, "contracts", lambda s: {"BTCUSDT": dict(step=.001, minimum=100.0), "XYZUSDT": dict(step=1.0, minimum=5.0)}):
            self.assertAlmostEqual(a.marks()["1000PEPEUSDT"], .003)
            c = a.contracts()
        self.assertEqual((c["BTCUSDT"]["step"], round(c["BTCUSDT"]["minimum"], 6), c["XYZUSDT"]["minimum"]), (.0001, 4.0, 5.0))

    def test_book_is_sorted_and_scaled(self):
        a = live()
        with mock.patch.object(u.e, "ask", answer(book=dict(bids=[[2e-6, 5e6], [2.9e-6, 1e6]], asks=[[4e-6, 1e6], [2.92e-6, 2e6]]))):
            bids, asks = a.book("1000PEPEUSDT")
        np.testing.assert_allclose(bids[0], (.0029, 1000.0))
        np.testing.assert_allclose(asks[0], (.00292, 2000.0))

    def test_coin_removed_from_kraken_is_settled(self):
        with mock.patch.object(b.Binance, "marks", lambda s: {"RUNEUSDT": 2.0}):
            self.assertAlmostEqual(live().book("RUNEUSDT")[0][0][0], 1.96)

    def test_missing_or_suspended_book_waits(self):
        a = live()
        for reply in (None, dict(result="error"), dict(orderBook={})):
            with mock.patch.object(u.e, "ask", lambda *q, **k: reply), self.assertRaises(OSError):
                a.book("BTCUSDT")
        for state in ("suspended", "postOnly"):
            a.quotes = {"PF_XBTUSD": {state: True}}
            with mock.patch.object(u.e, "ask", answer(book=dict(bids=[[1, 1]], asks=[[1.001, 1]]))), self.assertRaises(OSError):
                a.book("BTCUSDT")
        a.quotes = {}
        for bids, asks in (([], [[1, 1]]), ([[1, 1]], []), ([[1, 1]], [[1.9, 1]])):         # prázdná nebo rozpadlá kniha
            with mock.patch.object(u.e, "ask", answer(book=dict(bids=bids, asks=asks))), self.assertRaises(OSError):
                a.book("BTCUSDT")

    def test_funding_from_quotes_and_from_history_after_outage(self):
        a, hour = live(), NOW // HOUR * HOUR
        old = [dict(timestamp=pd.Timestamp(hour - k * HOUR, unit="ms", tz="UTC").isoformat(), relativeFundingRate=k * 1e-4) for k in (3, 2, 1)]
        with mock.patch.object(u.e, "ask", answer(rates=old)):
            a.marks()
            got = a.paid("BTCUSDT", hour - 2 * HOUR + 1, NOW)
        self.assertEqual([(t - hour) // HOUR for t, _, _ in got], [-1, 0])
        self.assertEqual([r for _, r, _ in got], [1e-4, 1e-5])
        with mock.patch.object(u.e, "ask", lambda *q, **k: self.fail("historie není potřeba")):
            self.assertEqual(len(a.paid("BTCUSDT", hour, NOW)), 1)

    def test_incomplete_quotes_stop_the_pass(self):
        with mock.patch.object(u.e, "ask", answer(tickers=5)), self.assertRaises(ValueError):
            live().marks()


class PageTest(unittest.TestCase):
    def state(self, **k):
        return dict(dict(equity=103.0, capital=100.0, peak=110.0, seen=NOW, halted=False, trades=3, fees=.1, slippage=.2, funding=.3, units={"AUSDT": 2.0, "<b>USDT": -1.0}, marks={"AUSDT": 5.0, "<b>USDT": 4.0}, entry={"AUSDT": 4.0, "<b>USDT": 3.0}), **k)

    def test_page_of_the_finished_account_points_to_the_new_one(self):
        with tempfile.TemporaryDirectory() as box:
            old, new = Path(box) / "bot97EU100" / "portfolio.html", Path(box) / "bot97EU100C"
            def start(bot, data, report):
                bot.data, bot.report = data, report
            with mock.patch.object(b.Bot, "__init__", start):
                u.Bot(new, new)                                                     # stará stránka být nemusí
                old.parent.mkdir()
                old.write_text(p.page(self.state(), pd.DataFrame(dict(time=[NOW], equity=[100.0])), pd.DataFrame(columns=["time", "side", "symbol", "value"]), .2, "97EU100", "Krakenu"), encoding="utf-8")
                self.assertIn("neozval", old.read_text(encoding="utf-8"))
                for _ in range(2):
                    u.Bot(new, new)
                    text = old.read_text(encoding="utf-8")
                    self.assertNotIn("neozval", text)
                    self.assertEqual(text.count("../bot97EU100C/portfolio.html"), 1)
                    self.assertIn("Virtuální bot 97EU100<", text)

    def test_page(self):
        n = 4000
        equity = pd.DataFrame(dict(time=NOW - (n - 1 - np.arange(n)) * 300_000, equity=np.linspace(100, 103, n)))
        trades = pd.DataFrame(dict(time=[NOW], side=["nákup"], symbol=["AUSDT"], value=[1.5]))
        text = p.page(self.state(), equity, trades, .2, "97EU100", "Krakenu")
        self.assertIn('<td>A<td>10,00<td class="u">+2,00', text)
        self.assertIn("&lt;b&gt;<td>4,00", text)
        self.assertNotIn("<b>USDT", text)
        self.assertIn("pokles z maxima 6,36 % (při 20 % vše zavře)", text)
        self.assertLess(text.count("L"), 1600)
        self.assertNotIn("zastavený", text)
        self.assertIn("zastavený", p.page(self.state(halted=True), equity.head(1), trades.head(0), .2, "97EU100", "Krakenu"))

    def test_bot_writes_page(self):
        with tempfile.TemporaryDirectory() as box:
            bot = u.Bot.__new__(u.Bot)
            bot.version, bot.data, bot.report, bot.s, bot.stop, bot.meta, bot.api = u.VERSION, Path(box), Path(box), self.state(), .2, dict(quarter="2022-01-01"), live()
            (Path(box) / "equity.csv").write_text(f"time,equity\n{NOW - 600_000},101.0\n{NOW - 300_000}\n{NOW},103.0\n", encoding="utf-8")
            (Path(box) / "trades.csv").write_text(f"time,side,symbol,value\n{NOW},nák\n", encoding="utf-8")
            with mock.patch.object(b.Bot, "write"):
                bot.write()
            text = (Path(box) / "portfolio.html").read_text(encoding="utf-8")
            self.assertEqual(json.loads((Path(box) / "kontrakty.json").read_text(encoding="utf-8"))["1000PEPEUSDT"], "PF_PEPEUSD")
        self.assertIn("103,00 USD", text)
        self.assertIn("Model je starší než čtvrtletí", text)
        self.assertNotRegex(text, r"\bnan\b")

    def test_day_follows_czech_time(self):
        at = [int(pd.Timestamp(t, tz="Europe/Prague").timestamp() * 1000) for t in ("2026-12-23 23:50", "2026-12-24 00:10", "2026-12-24 00:30")]
        text = p.page(self.state(), pd.DataFrame(dict(time=at, equity=[100.0, 102.0, 103.0])), pd.DataFrame(columns=["time", "side", "symbol", "value"]), .2, "97EU100", "Krakenu")
        self.assertIn('Dnes <b class="u">+3,00</b>', text)


if __name__ == "__main__":
    unittest.main()
